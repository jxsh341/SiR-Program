# M1 Stage 3 Gate 2 — Independent Review of F1–F4 Closure (READ-ONLY)

**Reviewed commit:** `ee1774464b6ecf440253d39dddf625290fe41f2e` (= HEAD at review time; working tree clean, 0 modified files before this report)
**Review type:** read-only, adversarial implementation review · **Execution: NONE** · **Authorization: NOT GRANTED** · no authorization record created
**Files inspected:** `src/m1/stage3_matrix.py` (515 lines), `tests/test_m1_stage3_runner_safety.py`, `tests/test_m1_stage3_runner_recovery.py`, `results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json`, `fly/api.py` (exception sites), `scripts/stage3_prereg.py`
**Tests/static checks run (substrate-free, established statically first):** module top-level imports are stdlib-only (stage3_matrix.py:47-56); heavy imports occur only inside `execute()`/`run_task_unit` and are skipped when `factories` is injected (line 375). Ran: `pytest tests/test_m1_stage3_runner_safety.py tests/test_m1_stage3_runner_recovery.py` → **13/13 PASS**; `python -m src.m1.stage3_matrix --preflight-only` → exit 0, PREFLIGHT_OK (runner_sha256 `12806f6f…5d9e`); `freeze-check` → FREEZE_INTACT=True. **No substrate acquisition, no initialization, no experimental execution occurred.** ALS/Icarus untouched; frozen package byte-identical.

## Verdicts

| finding | verdict |
|---|---|
| F1 authorization provenance | **PARTIAL** (defect D2, residual R1) |
| F2 runtime failure containment | **PASS** (residual R2, fail-safe) |
| F3 partial execution recovery | **FAIL — new critical defect D1 (concurrency), D3** |
| F4 evidence integrity | **PARTIAL** (defect D3, residual R3) |

### F1 — PARTIAL
Passes: resolved location outside `results/m1_stage3/` (line 170); resolved pinned-file refusal (156, 164); symlink/traversal handled correctly by `resolve()` on both the record and the pinned set (a record outside that symlinks into the frozen outdir resolves inside it and is refused); required fields `author`/`created`/`scope`/`statement` (165-168); exact `runner_sha256`/`prereg_sha256`/`seed_manifest_sha256` (160-162); runner self-hash computed from actual file contents at runtime (main, line 484) — a post-authorization runner modification fails closed with exit 3; missing/unreadable/malformed record fails closed (`record_exists`, 158-163) with no substrate imports (gates precede `execute()`; proven by the NO_TORCH/NO_FLY test).
- **D2 (minor):** the WP requires an absolute path; the raw argument is never checked with `is_absolute()` — `Path(auth_path).resolve()` (155) silently absolutizes relative paths against the cwd. The resolved-location constraint still holds, so exploitability is low, but the specified check is not implemented as written.
- **R1:** `scope` is free text and never machine-compared to the frozen protocol; the hash bindings prevent executing a *different* protocol, but the scope field itself cannot constrain anything.

### F2 — PASS
`fly/api.py:399` is the only guard site and always raises `LifecycleError("stability guard fired: …")` with spike counts; `classify_exception` (293-299) matches the message → GUARD_FIRED (frozen precedence 1), full error string (incl. counts) retained in the outcome. GUARD_FIRED ≠ COMPLETED, so a guard event can never be scored as success; the affected unit is finished with its status and the matrix continues per the frozen exclusion rules; each subsequent unit gets a fresh adapter (created inside the loop, 426). `except Exception` → FAILED, never success (445-448). KeyboardInterrupt → INTERRUPTED + atomic flush + exit 130 (439-444); if flushing itself fails, the unit remains RUNNING/open → next run refuses without `--resume` (fail-closed). **R2 (fail-safe residual):** `type(exc).__name__ == "LifecycleError"` also matches 5 non-guard lifecycle errors (api.py:268,276,278,300,413,607), so those are over-classified as GUARD_FIRED — the most conservative verdict, never a success; diagnostics retained. Not a safety defect.

### F3 — FAIL (new critical defect D1; D3)
Passes: atomic tmp+`os.replace` writes (`atomic_write_json`, 97-102; `.tmp` leftovers are never read); a partial file cannot be interpreted as a completed unit; completed/final units are skipped (413-414); open units without `--resume` → exit 4 running nothing (404-408); resume uses a distinct attempt id (`.rN`, 424) with a fresh adapter (426) and the original seeds re-derived from the hash-pinned plan; one-resume limit then EXCLUDED (419-421); crash between acquisition and checkpoint leaves the unit RUNNING/open, never completed (begin at 433 precedes the run); corrupted unit log → `CorruptUnitLog` exit 5.
- **D1 (CRITICAL, new):** nothing rejects concurrent runner processes — no lock file, no flock, no pid check (grep: none). Two simultaneous processes can both `begin()` the same unit and both acquire it → **duplicate acquisition of one experimental unit**, violating the frozen independence rules. The WP explicitly requires either mutual exclusion or explicit rejection; neither exists.
- **D3:** `UnitLog.begin` keys records by `unit_id` and overwrites (281), so a unit's attempt history is compressed to the latest record; the earlier `.r0` attempt is visible only via the `attempts` counter, not as its own evidence record.

### F4 — PARTIAL
Passes: every unit record carries protocol/runner/seed-manifest sha256, unit_id, attempt_id, attempts, full seeds, adapter_instance_id, kind, status, outcome (427-429) — test-asserted; hashes computed from actual file contents (`sha256_file`); results are rebuilt from final log records each run and written atomically after every unit (451), so aggregation cannot erase historical units; failed/interrupted units carry their status and cannot appear as COMPLETED; excluded units remain visible; final results header carries provenance.
- **D3 (shared with F3):** attempt-level history is not preserved as separate records (see F3) — resume attempts are distinguishable only via the final record's `attempt_id`.
- **R3:** journal evidence is stored as a hash over the journal's dicts (acquisition: locally built event list, 318-325; task: `coord.journal.as_dicts()`, 355) — computed from actual contents, but the underlying journal entries are not persisted in the unit evidence, so the hash cannot be independently re-verified from the artefact alone.

## Cross-finding adversarial scenarios examined
Authorization-then-runner-modified → runtime self-hash check defeats (exit 3) ✓ · interruption immediately after acquisition → unit open, never completed ✓ · interruption during atomic replace → replace is atomic, `.tmp` ignored ✓ · guard then matrix continuation ✓ · resume after partially completed unit → fresh adapter, new attempt id, original seeds ✓ · corrupted/missing unit log → exit 5, fail closed ✓ · **two simultaneous runner processes → NOT handled (D1)** · completed unit with interrupted final aggregation → unit log is the source of truth and results are rebuilt from it ✓ · valid authorization with incorrect scope text → not machine-enforced (R1; hashes still pin the executable protocol).

## Final verdict: **NOT YET SAFE TO AUTHORIZE**
D1 (no concurrent-execution rejection) is a critical residual safety defect; D2 and D3 are secondary. Per the review protocol, defects are documented and NOT repaired here.

## Residual risks / limitations
R1 scope field unenforced · R2 lifecycle-error over-classification (fail-safe) · R3 journal stored as hash only. Review limitation: static + factory-injected tests only; no substrate code was executed.
