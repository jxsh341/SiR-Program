# M1 Stage 3 Gate 2 — Final Independent Safety Review

**Review type:** read-only, adversarial implementation review (final; no code changed by this review)
**Commit under review:** `a17866e` (remediation) + `69b20aa` (remediation reports)
**Runner SHA256 under review:** `0684ddc6f6a03128402be58fcbbc1439e9a488f9f7d754ba35039206537a0a36`
**Frozen protocol:** `M1-STAGE3-GATE1` v1.0.0 — `execution_authorized=false` (unchanged)
**Reviewer scope:** five questions only (D1, D2, D3, R1, R3). Protocol, architecture and scientific-design questions were not reopened.

## Verdict summary

| # | question | verdict |
|---|---|---|
| 1 | D1 — can two independent processes ever acquire the same experimental namespace concurrently? | **PASS** |
| 2 | D2 — can authorization path validation be bypassed? | **PASS** |
| 3 | D3 — can an interrupted or resumed attempt overwrite or conceal its experimental history? | **PASS** |
| 4 | R1 — can an authorization record grant a broader scope than the frozen protocol permits? | **PASS** |
| 5 | R3 — can journal corruption, missing entries or altered ordering escape detection? | **PASS** |

**Decision-rule outcome: all five pass → proceed to the separate human Gate 2 authorization decision.**
This report does not authorize execution. **GATE 2 remains NOT AUTHORIZED** until a human authorization decision is recorded out of band against this exact runner hash.

## Evidence base

- 65 adversarial probes + 1 hard-kill crash probe, executed first-hand during this review, substrate-free (probe source and raw results: `…/hermes/cache/scratch/final_review/probe_results.json`; all 65 probes reported `ok=true`, 0 failures).
- Repo's own tests at the reviewed commit: `tests/test_m1_stage3_remediation.py` + safety + recovery → **25 passed, 2 skipped**; full Hybrid suite → **221 passed, 5 skipped**.
- `scripts/stage3_prereg.py freeze-check` → **FREEZE_INTACT=True**; prereg `719a8130…`, seed manifest `7c735b91…` unchanged; `results/m1_stage3/` holds only the four frozen files; no `execution/` directory.
- ALS repo (`artificial_cns`, @ `f901870`) and Icarus repo (`fly-cognition`, @ `8a757c7`) untouched; working tree clean apart from this report.

## Q1 — D1, concurrent acquisition of one namespace: **PASS**

**Code.** `src/m1/stage3_lock.py:99-182` — acquisition is a single atomic OS call (`msvcrt.locking(fd, LK_NBLCK, 1)` on Windows, `fcntl.flock(LOCK_EX|LOCK_NB)` on POSIX); no check-then-create window. The lock identity is `namespace_id(protocol_id, prereg_sha256, seed_manifest_sha256)` (`stage3_lock.py:52-60`) — no path and no runner hash — so an alternative `--out` or authorization file cannot reach a different lock. `src/m1/stage3_matrix.py:499-512` acquires before the lazy substrate imports; `main()` (`:715-724`) acquires before `execute()` and returns exit 6 on refusal.

**Probe evidence.**
- 3 independent OS processes, barrier-synchronized, distinct output dirs, same namespace → rcs **`[6, 0, 6]`**: exactly one executed.
- The two refused processes wrote **no** ledger and no `units.json`, and `torch` / `fly` / `artificial_cns` were absent from their `sys.modules`.
- Acquisition marker contained **exactly one** `acq-rep0` and one `acq-rep1` → no duplicate acquisition.
- Exactly **one** lock file existed for the namespace (`fccce3094fbfba67.lock`) despite three different output paths.
- While an owner was alive, a second acquirer was refused (`held_by_other_process`).
- After `SIGKILL` of the owner, the lock was immediately re-acquirable — release is **kernel-driven**, never inferred from a file timestamp (`stage3_lock.py:3-24` documents this guarantee).

**Test evidence.** `tests/test_m1_stage3_remediation.py::test_d1_two_processes_compete_for_one_namespace`, `::test_d1_alternative_output_path_cannot_bypass_namespace` (rcs `[0,6]` / `[0,6,6]`), `::test_d1_lock_is_released_after_normal_completion`, `::test_d1_lock_is_released_after_handled_interruption`, `::test_d1_stale_or_malformed_lock_state_is_handled_conservatively`, `::test_d1_process_that_cannot_establish_ownership_fails_closed`.

**Finding.** No path was found by which two processes hold the same namespace concurrently. Cross-host and network-filesystem cases are out of scope and documented as limitations (`stage3_lock.py:26-37`).

## Q2 — D2, authorization path validation: **PASS**

**Code.** `stage3_matrix.py:210-216` rejects any non-absolute path **before** `resolve()` and returns only `{"check": "path_is_absolute", "ok": false}`; `:218-221` resolves and loads; `:236-237` rejects a record inside the frozen outdir or resolving onto a freeze-pinned file.

**Probe evidence.**
- `auth_rel.json`, `./auth_rel.json`, `C:auth_rel.json` (Windows drive-relative), `..\auth_rel.json` → **all rejected** with exactly the single `path_is_absolute` check — i.e. no filesystem access occurred.
- Missing record and malformed JSON → rejected (`record_exists=false`).
- A record written **inside** `results/m1_stage3/` → rejected (`record_outside_frozen_outdir=false`).
- An absolute path containing `..` segments → normalized by `resolve()` and then fully verified (not a bypass: normalization happens only after absoluteness is established).
- CLI with a relative `--authorization` → exit **3**, `path_is_absolute` reported, no substrate loaded, no lock file created (repo test `test_d2_invalid_path_fails_closed_before_substrate_or_output`; this review re-verified the ordering end-to-end).

**Finding.** No bypass found. **Convention-vs-proven caveat:** the symlink-onto-pinned-file case could not be executed on this host (`WinError 1314`, symlink privilege absent; the repo's own test is skipped here for the same reason). That path is therefore verified by code reading — `record_not_a_pinned_file` compares the *resolved* path against the resolved pinned set (`stage3_matrix.py:219,237`) — and by the "record inside frozen outdir" probe, not by an executed symlink attack.

## Q3 — D3, interruption/resume cannot overwrite or conceal history: **PASS**

**Code.** `src/m1/attempt_ledger.py:110-227` — the ledger is append-only JSONL; `attempt_begin` carries the unit's seeds, adapter instance id, provenance and `resumes_attempt_id`; `attempt_end` carries the terminal status and journal evidence; `attempt_excluded` references (never rewrites) an attempt. Unit status is derived from the complete history (`attempt_ledger.py:276-286`); `units.json` is a derived view only (`stage3_matrix.py:352-361`).

**Probe evidence (interrupt → resume).**
- Interrupt inside a unit → rc **130**, unit left `INTERRUPTED` (never `COMPLETED`).
- `--resume` → rc 0; the original attempt `acq-rep1.r0` is **still present with status INTERRUPTED**; the new attempt `acq-rep1.r1` records `resumes_attempt_id=acq-rep1.r0`, **identical seeds**, and a **different adapter instance id**.
- The interrupted attempt's journal was retained, marked `complete=false`, and still verified.
- The derived view lists both attempts (`attempt_count=2`, `['acq-rep1.r0','acq-rep1.r1']`) with final status COMPLETED; attempt ids are unique.

**Probe evidence (hard kill between `attempt_begin` and `attempt_end`).**
- The ledger contained exactly one `attempt_begin` (status RUNNING), no end event; derived status **RUNNING**.
- A fresh process refused to continue: `PARTIAL_RUN_DETECTED`, rc **4** — no silent re-acquisition of a unit whose substrate state is uncertain.
- With `--resume`: rc 0, attempt ids `['acq-rep0.r0','acq-rep0.r1']`, `resumes_attempt_id='acq-rep0.r0'`, **r0 still present and still unfinished** (never rewritten as COMPLETED). History is extended, never replaced.

**Tamper evidence (each case → `CorruptAttemptHistory` → runner exit 5, "CORRUPT_ATTEMPT_HISTORY — refusing to run").**
torn trailing record; duplicate attempt id; `attempt_end` before its `attempt_begin`; seed assignment changed between attempts of one unit; a new `attempt_begin` for an already-COMPLETED unit.

**Finding.** No overwrite, no concealment, and no silent reconstruction path found. Failed/interrupted/guarded/resumed/excluded attempts all remain in the ledger and in the aggregation.

## Q4 — R1, scope cannot exceed the frozen protocol: **PASS**

**Code.** `stage3_matrix.py:182-187, 227, 243-245` — the permitted scope is a **single exact string** derived from the frozen manifest identity (`M1-STAGE3-GATE1:1.0.0:stage3-full-matrix`); the record's `scope` must equal it (equality, not containment) and the `statement` must name it. The scope cannot be widened by a record because it is computed from the frozen manifest, not read from the record.

**Probe evidence.** Exact scope accepted; scope with a trailing space, broadened scope (`+extras`), another protocol's scope, missing scope, empty scope, valid-hashes-with-wrong-scope → **all rejected** (failing check `scope_is_permitted_scope`); statement that does not name the operation → rejected (`statement_identifies_permitted_operation`); `authorized=false`, wrong `protocol_version`, wrong `runner_sha256` → rejected.

**Finding.** No record can grant a broader scope; valid hashes cannot compensate for an invalid scope.

## Q5 — R3, journal corruption / missing entries / altered ordering: **PASS**

**Code.** `attempt_ledger.py:59-106` — `journal_block` stores the ordered entries plus chain head and entry count; `verify_journal_block` re-derives the chain and checks entry structure, count, head and attempt binding. `stage3_matrix.py:468-476` verifies the subsystem's own journal before accepting it (an integrity failure fails the attempt `FAILED`); `attempt_ledger.py:207-214` re-verifies every attempt's journal on every ledger load, so tampering is detected at recovery time, not only at write time. Entries are never regenerated from a bare hash.

**Probe evidence.** Against a valid 4-entry chain: altered payload, reordered entries, dropped middle entry (with the count "fixed"), dropped middle entry (stale count), truncated entry list, forged head hash, entry bound to a foreign attempt id, missing required key, non-object payload → **every case verified False**. End-to-end: a journal entry altered *inside the persisted ledger* was rejected on load ("journal evidence for attempt acq-rep0.r0 failed verification") and the runner failed closed with rc **5**.

**Scope-of-guarantee note (not a defect against this question).** The chain covers entry *content*. Event-level fields of the ledger (e.g. the `outcome` payload) are validated structurally (attempt id, unit id, status vocabulary, journal verification) but are not themselves hashed into a chain, so substituting an outcome payload while keeping a valid journal block would not be detected by the chain. That requires write access to the evidence file, i.e. the same trust boundary as the ledger file itself; the ledger is not cryptographically sealed against an attacker who can rewrite it wholesale. This is stated for transparency, not as a failure of Q5 (journal corruption, missing entries and altered ordering are all detected).

## Integration check (all five together)

With a **valid** authorization record (scratch fixture) and the namespace lock held by another process, the real CLI path returned exit **6** with `LOCK_REFUSED … held_by_other_process`, imported **no** substrate (`NO_TORCH`, `NO_FLY`), created no ledger and printed no `EXECUTION_COMPLETE`. Ordering confirmed: preflight → authorization (D2 + R1) → namespace lock (D1) → execution; no substrate import precedes the lock.

## Observations and limitations (non-blocking, no fix applied)

1. **API hardening (Q1).** `execute()` does not assert that a caller-supplied `lock=` object is actually held or that its namespace matches the provenance. A probe that passed a never-acquired lock ran unlocked. This is **not reachable from the production entry point** — `main()` acquires the lock and exits 6 on failure (`stage3_matrix.py:715-724`) — so it is not a critical safety defect under the decision rule and no fix was applied (the review is read-only; the reviewed hash must stay stable). A two-line assertion (`if lock is not None and not lock.held(): return 6`) is recommended for a future change.
2. **Symlink path (Q2)** could not be exercised on this host (no symlink privilege); verified by code reading only — see the caveat above.
3. **Advisory lock (Q1).** Protection is cooperative: a foreign process that ignores the module could still write into an evidence directory. Mitigations are atomic writes and ledger conflict rejection, not prevention. Documented at `stage3_lock.py:26-37`.
4. **One host, one filesystem (Q1).** Windows byte-range locks and POSIX `flock` cover the supported local platforms; network filesystems are out of scope.
5. **Runtime lock state is not evidence.** During this review my own probe left a lock file behind after a hard kill; the repo's `test_d2_invalid_path_fails_closed_before_substrate_or_output` correctly flagged it. It was removed, and both test files were re-run green afterwards. `results/.m1_stage3_locks/` is git-ignored runtime state.

## Attestations

No substrate was initialized; no acquisition, retrieval, learning run or pilot was performed; no authorization record was created (the only records written were validation fixtures in scratch, and the CLI probe built on them was refused at the namespace lock); `execution_authorized` remains `false`; the frozen protocol, seed manifest, validation report and freeze manifest were not modified (`FREEZE_INTACT=True`); no historical n=8 result was promoted; no M1 capability claim is made. This review changed no source file — the only repository change is this report.

**Final status: GATE 2 NOT AUTHORIZED. Next step: the separate human authorization decision against runner SHA256 `0684ddc6f6a03128402be58fcbbc1439e9a488f9f7d754ba35039206537a0a36`.**
