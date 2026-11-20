# Independent Safety & Protocol Review — M1 Stage 3 Gate 2 v2

- **Target:** `src/m1/stage3_matrix_v2.py` (runner) + frozen package `results/m1_stage3_v2/`
  (`preregistration.json`, `seed_manifest.json`, `FROZEN_PROTOCOL_MANIFEST.json`, `validation_report.json`)
- **Review type:** read-only, adversarial implementation review. **No execution, no acquisition,
  no modification of the frozen v2 package, no promotion of v1 evidence.**
- **Method:** static source inspection of the runner and the real substrates it drives
  (`fly/api.py`, `fly/plasticity.py`, `src/m1/real_icarus.py`, `src/m1/location_mapping.py`,
  `src/m1/attempt_ledger.py`, `src/m1/stage3_lock.py`, `src/m1/journal.py`, `src/m1/coordinator.py`,
  `src/m1/evaluation.py`, `src/m1/environment.py`, `src/m1/state.py`, `src/m1/resume_worker.py`,
  `src/m1/experiment.py`, and the known-good v1 runner `src/m1/stage3_matrix.py`), plus read-only
  execution of `preflight_v2()` and the pure plan/unit builders (no substrate import, no trials).
- **Preflight re-run during this review:** `preflight_v2()` = **28/28 checks PASS**
  (`prereg_sha256=92da560d…8444e`, `seeds_sha256=302cdc3c…ac96a`); the frozen v2 manifest's four
  pinned files are byte-identical and `results/m1_stage3/` (v1) is still immutable with its
  execution evidence present. The runner is intentionally NOT freeze-pinned (pinned at
  authorization time), so review edits to it do not disturb the freeze.

## Verdict

The **frozen v2 package is internally consistent and correctly encodes the three RC1–RC3
corrections** (characterized acquisition path, read-only `present_cue` with guarded acquire,
full 93-unit matrix). The **runner's preflight and plan/unit construction are sound**. However,
the runner's **execution path does not yet match the real substrate/ledger/lock/authorization
APIs** it imports: eight findings (V2-F1…F8), four of them critical and blocking. These are
runner-only defects (the runner is not in the frozen manifest), fixable without touching the
frozen package. **Runtime behaviour of the 93 units is NOT established by this review** —
28/28 preflight proves consistency of the frozen package, not that the units behave correctly at
runtime; that requires the authorized execution.

## Review areas

### 1. Acquisition safety — VERIFIED at substrate level
- The stability guard is the substrate's own check, inside `run_trial`, on the **actual
  simulated spike count**: `fly/api.py:397-399` `fired = self.learning.guard.check(
  trial_spikes=result.n_spikes); if fired: raise LifecycleError(...)`; `result.n_spikes` is the
  emitted count from the LIF run (`fly/api.py:355`). `PlasticityGuard.check`
  (`fly/plasticity.py:110-117`) fires when `trial_spikes > max_spikes_per_trial` (150 000,
  `plasticity.py:86-89`). The check at `api.py:397` sits **outside** the `if learning.enabled`
  plasticity block (374-395), so it runs on every `run_trial` regardless of learning state; the
  only way to skip it is to avoid `run_trial`, but `acquire()` always uses `run_trial`
  (`api.py:417-418`). **It counts real spikes and cannot be bypassed by configuration.**
- The characterized stimulus is exactly what v2 uses: cue = 2-body GNG521 `(15957, 16327)`
  (`location_mapping.py:55-60`, `real_icarus.py:51`), drive = `sugar_R` 17 bodies @ 200 Hz
  (`real_icarus.py:63-77 characterized_drive_bodies`, `:451-467 load_cue_populations`); the
  frozen prereg pins `cue.body_ids` len 2 / `drive.body_ids_source == "sugar_R (17 bodies)"` /
  `rate_hz == 200.0` (preflight checks PASS).
- `V2GuardedIcarus.guarded_acquire` (`stage3_matrix_v2.py`) refuses any cue other than
  `resource_location`, any drive other than `kind='resource_location'` with a 2-int cell, and
  `n_trials > 20`; it resolves the cell via `location_id_for_cell` and delegates to
  `acquire_location`, which passes the 2-body cue + 17-body drive and **traces every trial's
  `n_spikes`** (`real_icarus.py:279-364`). The whole-`sugar_R`-as-cue configuration (the one that
  tripped the guard in the Icarus audit §5) is unreachable through the guarded adapter; `acquire`
  is remapped to `guarded_acquire`, and `erase` is in `FORBIDDEN_ICARUS_METHODS_V2`.

### 2. Retrieval isolation (`present_cue` read-only) — VERIFIED
- `fly/api.py:430-444 present_cue` calls `self.step(ev)` — **not** `run_trial`. `step()`
  (`api.py:358-365`) is "pure simulation (no plasticity, regardless of learning state)": it runs
  the LIF and observes but never touches `self.matrix` (weights change only in `run_trial` at
  `api.py:395` and in `erase` at `:460`). The event carries a **cue-only port, no drive**
  (`:436`), and the result's `weight_hash` is of the unchanged matrix (`:444`) — direct evidence
  of no weight mutation. It only reads `self.associations` (`:439`).
- `real_icarus.present_cue` (`real_icarus.py:165-233`) wraps `substrate.present_cue`; for
  `RESOURCE_SYMBOL` it sweeps the four location cues one at a time (never together), returning
  location identity from the cue/association id, never the readout (single-readout limitation
  preserved). The guarded adapter lists `present_cue` in both `allowed` and `read_only`.
- Retrieval is judged by the frozen criterion `is_retrieval` = readout ≥ 41.5 Hz **AND** a
  registered association for this cue **AND** above the cue's innate baseline
  (`location_mapping.py:155-168`), so an elevated MN9_L alone is never claimed as retrieval.

### 3. 93-unit completeness — VERIFIED (pure builder, read-only)
- `build_units_v2` produces **93 units = 8 `acq-rep` + 17 task families × 5 seeds** (85 task
  units). Every preregistered element maps to a family (T1→T2, shuffled-cue, memory-disabled,
  observation-only, chain, perturbation, obstacle, planning-disabled, random-policy,
  learning-disabled, impossible, resume-twin, restart-from-scratch, e2e + 3 comparison arms).
- All 17 `TASK_FAMILIES` are dispatched in `run_task_unit_v2`; an unknown family hits the
  final fallthrough returning `FAILED` — **no silently skipped condition**.

### 4. Experimental independence — VERIFIED
- Fresh adapter per unit: every `run_unit_v2` path constructs a new
  `factories["icarus"]()` / `factories["als"]()`; the Icarus adapter is shared **only** within one
  T1→T2 unit, exactly as the frozen `independence_rules` require.
- Seed hygiene (checked programmatically from the frozen seed manifest): all v2 Icarus seeds are
  disjoint from the consumed v1 execution streams (4 000 000-4 000 799 / 4 200 000+ /
  4 300 000+) **and** from all history (3 300 000-3 700 000); no duplicate v2 seeds; env seeds
  (200-204) and ALS seeds (600000-600004) are new vs v1; T2 env seeds (300-304) disjoint from T1.

### 5. Failure and recovery — PARTIAL: ledger exists but the runner misuses it (V2-F4, V2-F5)
- `AttemptLedger` (`attempt_ledger.py`) is append-only and fail-closed: it expects
  `attempt_begin` / `attempt_end` / `attempt_excluded` events carrying `attempt_id`,
  `attempt_index`, `seeds`, `adapter_instance_id`, provenance hashes and a verifiable
  `journal_block`; `_validate()` raises `CorruptAttemptHistory` on any unknown/duplicate/torn
  record (`attempt_ledger.py:157-227`). `unit_status()` is derived from the complete history.
- The v2 run loop (`stage3_matrix_v2.py:1073-1079`) appends bare
  `{"seq","unit_id","family","status","outcome"}` dicts, never calls `load()`, and writes no
  `attempt_begin/end` — the first append would raise `CorruptAttemptHistory("unknown ledger
  event None")`. It also has **no restart protection**: finished units are not skipped and there
  is no `--resume`, so a restart would silently re-acquire (violating the frozen independence
  rule and the no-silent-repeat requirement). The known-good v1 `_execute_locked`
  (`stage3_matrix.py:532-650`) does this correctly: `load()`, skip COMPLETED/GUARD_FIRED/FAILED/
  EXCLUDED, require `--resume` for INTERRUPTED, per-attempt fresh adapter, `journal_block`.
- The v2 loop also lacks per-unit exception containment (V2-F5): v1 wraps each unit
  (KeyboardInterrupt → INTERRUPTED; any Exception → `classify_exception`, guard raise →
  GUARD_FIRED precedence 1) and continues (`stage3_matrix.py:607-650`, `classify_exception` at
  `:364`). v2's loop would abort the whole matrix on one substrate exception with no ledger entry.

### 6. Evidence integrity — PARTIAL (V2-F7)
- v1 records full provenance in the results header and every `attempt_begin`: `protocol_id`,
  `protocol_sha256`, `seed_manifest_sha256`, `runner_sha256`, `adapter_instance_id`, plus the
  hash-chained journal block (`stage3_matrix.py:548,604,706-709`; `journal_block`/
  `verify_journal_block` in `attempt_ledger.py:59-106`). The v2 runner records `protocol_id`/
  `protocol_version` at results top-level and `journal_hash` per outcome, but **not**
  `runner_sha256`, `adapter_instance_id`, or `seed_manifest_sha256` per unit.

### 7. v1 separation — VERIFIED
- `preflight_v2` checks `v1_package_immutable` (recomputes every hash in
  `results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json`) and `v1_execution_evidence_present`
  (`results/m1_stage3/execution/stage3_results.json`) — both PASS. v2 writes only under
  `results/m1_stage3_v2/`; `analyze_v2` reads only the v2 execution dir; no v1 result file is
  imported or counted toward v2 acceptance; v2 seeds are disjoint from v1 (area 4).

## Findings (runner-only; the frozen package is untouched by all of these)

| ID | Severity | Blocks | Finding | Evidence |
|----|----------|--------|---------|----------|
| V2-F1 | critical | execution | `MatrixRunner.__init__` calls `namespace_id()` with no args → TypeError. Needs `namespace_id(protocol_id, prereg_sha256, seed_manifest_sha256)`. | `stage3_matrix_v2.py:1038`; `stage3_lock.py:52`; v1 usage `stage3_matrix.py:715-716` |
| V2-F2 | critical | execution | `with self.lock:` — `ExecutionLock` is not a context manager. Use `lock.acquire(runner_sha)` / `lock.release()` in try/finally. | `stage3_matrix_v2.py:1065`; `stage3_lock.py:63,99,196`; v1 `stage3_matrix.py:718-728` |
| V2-F3 | critical | execution | `_verify_authorization(dict, manifest, seeds_path, expected_scope=…)` has the wrong signature. Correct: `verify_authorization(auth_path: Path, runner_sha, prereg_sha, seeds_sha, manifest)`; compute `runner_sha = sha256_file(__file__)` and pass the auth **path**. | `stage3_matrix_v2.py:1057`; `stage3_matrix.py:190-191,684,688,697` |
| V2-F4 | critical | execution + safety | Ledger misused (bare dicts, no `load()`, no begin/end events, no provenance) → `CorruptAttemptHistory` on first append; no skip-finished / `--resume`, so a restart silently re-acquires. Mirror v1 `_execute_locked`. | `stage3_matrix_v2.py:1073-1079`; `attempt_ledger.py:166-167`; `stage3_matrix.py:532-650` |
| V2-F5 | high | safety | No per-unit try/except in the run loop; one substrate exception aborts the whole matrix with no ledger record. Add the v1 containment (INTERRUPTED on KeyboardInterrupt; `classify_exception`→GUARD_FIRED otherwise) and continue. | `stage3_matrix_v2.py` run loop; `stage3_matrix.py:607-650,364` |
| V2-F6 | high | resume-twin / criterion E | Runner calls `python -m src.m1.stage3_resume_v2`, which **does not exist**. The existing `resume_worker.py` restores **reference** adapters only (`resume_worker.py:41-42`), not real ALS/Icarus state, so it cannot preserve the acquired association across processes. Need a real-substrate resume worker that rebuilds `RealALSWorkingMemory` + `RealIcarusAssociativeMemory` from the checkpoint (adapter `snapshot`/`restore` via `export_state`/`import_state`, `real_icarus.py:241-257`) and resumes in a fresh process. | `stage3_matrix_v2.py:823`; `resume_worker.py:30-70`; `real_icarus.py:241-257` |
| V2-F7 | medium | evidence integrity | Per-unit provenance (`runner_sha256`, `adapter_instance_id`, `seed_manifest_sha256`, `protocol_sha256`) not recorded in v2 outcomes/ledger. Add to every `attempt_begin` + results header, as v1 does. | `stage3_matrix.py:548,604,706-709` |
| V2-F8 | medium | fidelity | `_run_episode` reimplements the episode loop + obstacle/perturb injection instead of reusing the frozen tested drivers in `experiment.py` (`run_t1`/`run_t2`/`_run_loop`/`run_resume_experiment`/`run_perturbation_probe`/`run_impossible_condition`) and `scenario.maybe_inject_obstacle`; risk of divergence from the frozen coordinator behaviour. (The Plan API itself is fine: `state.py:27-59` `Plan.steps`/`pending`/`next_step`, `PlanStep.action` is a dict.) | `stage3_matrix_v2.py:540-…`; `experiment.py:102-417`; `state.py:27-59` |

## What this review does NOT establish
Runtime behaviour of the 93 units. 28/28 preflight + the static checks above establish that the
frozen package is consistent and that the runner's preflight/plan/unit logic is correct; they do
not show that all units behave correctly at runtime, that the guard never fires spuriously, or
that the resume twin matches — that requires the authorized execution.

## Recommendation (gate to authorization)
1. Fix V2-F1…F8 **in the runner only** (the runner is not freeze-pinned, so the frozen package and
   the 28/28 preflight are unaffected). Re-run `preflight_v2` (must stay 28/28) and `py_compile`.
2. Only then issue the separate, explicit Gate 2 v2 authorization record, pinning the **reviewed
   runner_sha256** together with the frozen prereg/seed hashes and the one permitted scope
   `M1-STAGE3-GATE2:2.0.0:stage3-full-matrix`, external to the frozen outdir.
3. Execute `python -m src.m1.stage3_matrix_v2 … --authorization <record>`; analyze from the
   immutable results. Until then: no execution, no acquisition, no change to the frozen v2
   package, no promotion of v1 evidence.

