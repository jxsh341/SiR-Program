# Final Independent Review — SiR M1 Stage 3 Gate 2 v2 (remediated package)

- **Review type:** read-only. No acquisition, no pilot, no execution of any of the 93 units, no
  change to the frozen v2 package, no change to ALS or Icarus repositories, no authorization
  record created.
- **Runner under review:** `src/m1/stage3_matrix_v2.py`
  **Reviewed runner SHA256: `78b3faa1249e0b9db866d02b21f061e81aae1bca86a3b7eb1f4f965d3bd45a0f`**
  — recomputed during this review, matches the required value exactly.
- **Supporting files reviewed:** `src/m1/stage3_resume_v2.py`
  (`a3b0b5f6aec2164baf2ac4c4e1ece3d2f6d7550d79f7fbb785bdf7611c38e914`),
  `src/m1/real_icarus.py` additive `blank_trials`
  (`1bcec356c247899bfa15cd1d4dab54e4d99e27b03da289b7a9591814456908e7`; not freeze-pinned),
  `tests/test_m1_stage3_v2_remediation.py`, `docs/M1_STAGE3_GATE2_V2_REMEDIATION_REPORT.md`.
- **Frozen v2 package verified unchanged:** all 4 freeze-pinned files match
  `FROZEN_PROTOCOL_MANIFEST.json` (`preregistration.json`, `seed_manifest.json`,
  `validation_report.json`, `scripts/stage3_prereg_v2.py`); prereg sha256
  `92da560d066611f45c0bd164ba49c6d0baa120e71ce62c94c4ee7d18c098444e`, seed-manifest sha256
  `302cdc3c2ec02c89ae6270d3e7a464c6d7195bbe15e2589f4ad24311b38ac96a`.
- **v1 separation verified:** `git status` shows no modification under `results/m1_stage3/` or
  `src/m1/stage3_matrix.py` (last v1 commit `e907a95`); `preflight_v2` checks
  `v1_package_immutable` and `v1_execution_evidence_present` both PASS.
- **Method:** static source inspection of the runner and the real APIs it calls
  (`stage3_lock.py`, `attempt_ledger.py`, `stage3_matrix.py:185-247,364-370`, `coordinator.py:557-597`,
  `environment.py`, `experiment.py`, `scenario.py`, `real_icarus.py`, `real_als.py`,
  `fly/api.py`, `fly/plasticity.py`, `src/integration/als_real.py`), plus read-only execution of
  pure builders and the non-experimental test suite. **No substrate was loaded and no trial ran.**
- **Non-experimental evidence re-run during this review:** `preflight_v2()` = **28/28 PASS**;
  `py_compile` on runner + resume worker + tests = OK;
  `pytest tests/test_m1_stage3_v2_remediation.py` = **12/12 PASS** (all use injected fake
  unit-runners / dummy adapter factories; no substrate load, no acquisition);
  relevant suite (v2 remediation + runner safety/recovery + v1 remediation + cross-process
  resume + location mapping) = **35 passed, 2 skipped**.

## Verdict

**READY TO AUTHORIZE.** All eight findings V2-F1…V2-F8 are resolved with file:line evidence and
non-experimental tests; the lock/authorization/ledger pipeline is coherent and fail-closed;
completed or uncertain units cannot be silently reacquired; the 150,000-spike guard is absolute;
real-substrate resume fails closed and never accepts an environment hash match alone; the frozen
v2 package and the v1 evidence are byte-identical. Explicit limitations are listed at the end —
none blocks authorization; runtime behaviour of the 93 units is established only by the
authorized execution itself (convention-vs-proven, stated below).

## Findings

| ID | Severity (original) | Verdict | Blocks authorization | Fix location | Evidence / reproduction |
|----|--------------------|---------|----------------------|--------------|--------------------------|
| V2-F1 namespace | critical | **PASS** | No | `stage3_matrix_v2.py:1105-1107` calls `namespace_id(protocol_id, protocol_sha256, seed_manifest_sha256)`; `stage3_lock.py:52-60` | `test_f1_namespace_derived_from_protocol_prereg_seeds`: lock file appears under the derived namespace, both units ran |
| V2-F2 lock lifecycle | critical | **PASS** | No | `execute_v2` `stage3_matrix_v2.py:1108-1118`: `ExecutionLock.acquire(runner_sha256)` at :1111 (rc 6 on refuse), `release()` in `finally` at :1116-1118; `stage3_lock.py:99,196` (not a context manager) | `test_f2_lock_released_on_all_exit_paths_and_contention_refuses`: held lock → rc 6, zero units; KeyboardInterrupt → rc 130 and a later `acquire()` succeeds (proves release) |
| V2-F3 authorization | critical | **PASS** | No | `run_matrix_v2` `stage3_matrix_v2.py:1238,1242-1251` computes `runner_sha=sha256_file(__file__)` and calls `verify_authorization(Path(auth), runner_sha, prereg_sha, seeds_sha, manifest, frozen_outdir=outdir)` at :1247; real signature `stage3_matrix.py:190-247` | `test_f3_authorization_signature_and_mismatch`: valid record → 93 units run; tampered runner hash → rc 3 `authorization_failed`, zero runs; no record → rc 3 `not_authorized` |
| V2-F4 ledger / resume | critical (exec+safety) | **PASS** | No | `_execute_locked_v2` `stage3_matrix_v2.py:1127-1131` (`load()`, rc 5 fail-closed), :1148-1159 (skip `FINAL_STATUSES`), :1152-1153 (open units without `--resume` → rc 4), :1160-1171 (max attempts → `attempt_excluded` EXCLUDED), :1172-1186 (new `attempt_id`, `resumes_attempt_id`, fresh adapter, `begin.update(provenance)`); `attempt_ledger.py:47-49,119-138,157-227,276-286` | `test_f4_ledger_events_skip_finished_and_resume` (begin/end sequence, finished-unit skip, torn ledger → rc 5); `test_f4_open_unit_requires_resume_then_fresh_attempt` (rc 4 without resume; with resume: new attempt id, fresh adapter, INTERRUPTED→COMPLETED, `attempt_count==2`) |
| V2-F5 containment | high (safety) | **PASS** | No | `stage3_matrix_v2.py:1187-1198` KeyboardInterrupt → INTERRUPTED + rc 130; :1199-1220 any Exception → `classify_exception` (`stage3_matrix.py:364-370`, guard raise → `GUARD_FIRED` precedence 1) + `attempt_end` + continue | `test_f5_guard_exception_contained_and_matrix_continues` (GUARD_FIRED unit, sibling COMPLETED, rc 0); `test_f5_generic_exception_recorded_as_failed_not_abort` |
| V2-F6 real-substrate resume | high (criterion E) | **PASS** (with stated boundary limits, §F6) | No | new `src/m1/stage3_resume_v2.py:36-93` rebuilds real env/ALS/Icarus from the checkpoint, `coord.restore_checkpoint`, fails closed (`recovery_established=False`, :71-79) unless env hash matches AND both adapters present AND restore succeeded; runner classifies EXCLUDED at `stage3_matrix_v2.py:843-849` and requires twin final-hash match + identical footprint + 0 repeated actions + valid journal at :858-866 | `test_f6_resume_worker_establishes_recovery_and_matches_twin` (bit-exact `final_state_hash`, valid journal chain vs frozen twin); `test_f6_incomplete_checkpoint_is_not_recovery` (stripped adapters → `recovery_established` False) |
| V2-F7 provenance | medium | **PASS** | No | results header `stage3_matrix_v2.py:1138-1146` (`protocol_id/version/sha256`, `seed_manifest_sha256`, `runner_sha256`, lock evidence); every `attempt_begin` gets `begin.update(provenance)` at :1185; derived view `attempt_ledger.py:292-323` carries seeds, `adapter_instance_id`, `resumes_attempt_id`, all hashes, journal hash; journal blocks hash-chained and re-verified on load (`attempt_ledger.py:207-214`) | `test_f7_results_header_carries_full_provenance`; F4 begin-event assertions |
| V2-F8 frozen drivers | medium | **PASS** | No | `_run_episode` `stage3_matrix_v2.py:526-590` uses the frozen `scenario.maybe_inject_obstacle` (:546,:563) — the same object `experiment.py:49` binds as `_maybe_inject_obstacle` and `_run_loop` calls (:181); the resume worker delegates the plain loop to the frozen `experiment._run_loop` (`stage3_resume_v2.py:42,80`). The one unavoidable difference (env built with `canonical_resource_location`, a v2 feature `make_coordinator` predates; plus perturb/interrupt/score extras) is documented at :531-538 and pinned by test | `test_f8_episode_loop_equivalent_to_frozen_driver`: identical per-step hashes and final `state_hash` vs `make_coordinator("full",…)`+`_run_loop` |

## Review objectives cross-check

| # | Objective | Verdict | Where verified |
|---|-----------|---------|----------------|
| 1 | V2-F1…F8 genuinely resolved | PASS | findings table above |
| 2 | Lock + authorization + ledger work together | PASS | order in `run_matrix_v2`/`execute_v2` `stage3_matrix_v2.py:1234-1258,1104-1119`: preflight (rc 2) → `runner_sha` → authorization path check (rc 3) → **lock before any substrate import** (factories lazy at :1132-1133, acquired :1111) → ledger `load()` (rc 5) → open-unit resume gate (rc 4) → per-unit loop; lock released in `finally` :1116-1118 |
| 3 | Completed/uncertain units cannot be silently reacquired | PASS | `FINAL_STATUSES` skipped :1148-1159; ledger `_validate` forbids begin after final/excluded and duplicate attempt ids (`attempt_ledger.py:173-179`), seeds immutable per unit (:189-194); open units need `--resume` :1152-1153; ≥`MAX_ATTEMPTS_PER_UNIT` open → EXCLUDED :1160-1171 |
| 4 | Interruption/termination/recovery preserve integrity | PASS | KeyboardInterrupt → INTERRUPTED + rc 130 (:1189-1198); SIGKILL → OS drops the lock (`stage3_lock.py:15-18`, kernel-decided, never timestamp-guessed), ledger keeps a begin-only attempt → `unit_status` = RUNNING → next run without `--resume` rc 4, with `--resume` a NEW attempt + fresh adapter; tested in `test_f2…`, `test_f4_open_unit…` |
| 5 | Real-substrate resume, no false recovery | PASS | §F6 below |
| 6 | Frozen drivers reused correctly | PASS | V2-F8 row |
| 7 | All 93 units executable, conditions retained | PASS | §Completeness below |
| 8 | Provenance sufficient to reconstruct each attempt | PASS | §Provenance below |
| 9 | 150,000-spike guard absolute, unbypassable | PASS | §Guard below |
| 10 | v1 package + historical evidence untouched | PASS | hashes above + `git status` + preflight `v1_package_immutable`/`v1_execution_evidence_present` |

## F6 deep-dive — what is restored, reconstructed, unrecoverable (ALS + Icarus)

The checkpoint (`coordinator.py:557-583`) carries: `cognitive_state`, hash-chained `journal`,
`env` snapshot, `working_memory.capture()`, `associative_memory.snapshot()`, `config`, counters,
`learning_records`. `restore_checkpoint` (`coordinator.py:585-597`) restores each, calling
`wm.restore(...)` / `am.restore(...)` only when the adapter and the checkpoint section both exist.

**Icarus (associative memory) — RESTORED, hash-verified.**
`RealIcarusAssociativeMemory.snapshot` (`real_icarus.py:241-246`) = `substrate.export_state()` +
the adapter-side `_locations` map. `export_state` (`fly/api.py:525-546`) serializes the full weight
matrix as COO triplets, `node_ids`, `lif_params`, the learning controller, `body` state,
`readout_body_id`, `trial_index`, `phase`, `weight_hash`, and **all registered associations**
(cue, edges, footprint_sha256, n_trials). `restore` (`real_icarus.py:248-257`) calls
`FlySubstrate.import_state`, which **raises `SchemaError` on a weight_hash mismatch**
(`api.py:559-560`), then initialize/resume/re-arm. So the learned connectome and the acquired
association are restored byte-verifiably, not reconstructed. Plain `step()`/`run_trial()` call
`_run(event)` with `init_v_mV=None` (`api.py:319,338`), i.e. membrane voltage is reset per call —
only `StatefulStepper` carries `v` across calls (`api.py:596-631`), and neither the runner nor the
coordinator uses it. The checkpoint is taken at a coordinator action boundary (= between substrate
calls), so there is no within-call membrane state to lose. **Unrecoverable:** nothing material for
the plain step/run_trial path; a `StatefulStepper`'s carried `v` would not survive (it has its own
`to_dict`, unused here).

**ALS (working memory) — model RECONSTRUCTED from the frozen ALS checkpoint, session state RESTORED.**
`als_step` (`src/integration/als_real.py:130-138`) is a forward `self.model.step(graph, state)` —
no optimizer/backward, so the GNN parameters are **not mutated during the episode**; they are
rebuilt deterministically by `load_real_als(seed=…)` (`als_real.py:165`, `real_als.py:112-122`) from
the delivered ALS checkpoint + the unit's frozen ALS seed. The only episode-varying ALS state is the
session hidden-state tensor, which `capture()` (`real_als.py:362-375`) serializes and `restore()`
(:377-383) restores exactly (tensor → JSON → `json_revive` → float32 round-trips exactly). The
process-local `_live_handle` is dropped on restore (:382) and re-labelled at the next boundary —
**unrecoverable by design and non-authoritative** (`inspect_state` labels ALS state
`authoritative_for_progress: False`, :163).

**Why an environment hash match alone is NOT accepted.** The worker (`stage3_resume_v2.py:65-70`)
requires `env_matches AND wm_restored AND am_restored AND no restore_error`; the Icarus
`import_state` weight-hash check makes `am_restored` cryptographic, and any restore exception sets
`restore_error` → `recovery_established=False` → fail-closed return (:71-79). The runner then
(`stage3_matrix_v2.py:843-866`) classifies the resume-twin **EXCLUDED** unless
`recovery_established`, AND additionally requires the resumed child's final world hash to equal the
uninterrupted twin's, the T1 acquisition footprints to be identical (same frozen seed → deterministic
acquisition), zero repeated completed actions, and a valid journal chain. Only then is the unit
COMPLETED. So neural-substrate recovery is proven by (a) hash-verified Icarus weights + restored
associations, (b) exact ALS session-state restore over deterministically rebuilt ALS weights,
(c) twin end-to-end hash/footprint equality — never by the env hash alone.

## Guard (objective 9) — the 150,000-spike budget is absolute

- The guard lives in the substrate, inside `run_trial`, on the **actual simulated spike count**:
  `fly/api.py:397-399` `fired = self.learning.guard.check(trial_spikes=result.n_spikes); if fired:
  raise LifecycleError("stability guard fired: …")`; `result.n_spikes` is the LIF run's emitted count
  (`api.py:355`). The check at :397 sits **outside** the `if learning.enabled` plasticity block
  (:374-395), so it runs on every `run_trial` regardless of learning state.
  `PlasticityGuard.check` (`fly/plasticity.py:110-117`) fires when `trial_spikes >
  max_spikes_per_trial` (150 000, `plasticity.py:86-89`); the substrate default is
  `PlasticityGuard(StabilityThresholds(150_000, …))` (`api.py:188`), and `real_icarus.py:60`
  `DEFAULT_MAX_SPIKES_PER_TRIAL = 150_000`. `acquire()` always drives trials through `run_trial`
  (`api.py:417-418`), and v2's only acquisition path is `acquire_location` → `substrate.acquire`
  (`real_icarus.py:279-364`), which traces every trial's `n_spikes` and records `max_trial_spikes`
  / `spike_budget_per_trial`. The only non-`run_trial` paths are `step()` — `present_cue`
  (`api.py:430-444`, cue-only, no plasticity) and `blank_trials` (`real_icarus.py:414+`, no ports) —
  read-only/blank by construction, so the guard is not bypassed; it is simply not applicable to
  weight-free steps. **Not bypassable by configuration**; the only way to skip it is to not call
  `run_trial`, which acquisition cannot avoid. A guard raise maps to `GUARD_FIRED` (precedence 1,
  `stage3_matrix.py:364-370`) at unit level (`stage3_matrix_v2.py:1200`), is persisted, and the unit
  is then final (never re-attempted).
- The characterized stimulus is exactly what v2 drives: cue = 2-body GNG521
  (`location_mapping.py:113 cue_for_location`), drive = `sugar_R` 17 bodies @ 200 Hz
  (`real_icarus.py:63-77`), constructed in `default_factories` (`stage3_matrix_v2.py:432-451`).
  The whole-`sugar_R`-as-cue configuration that tripped the guard is unreachable: `guarded_acquire`
  (`stage3_matrix_v2.py:146-178`) refuses any other cue/drive/n_trials>20, and `erase` is in
  `FORBIDDEN_ICARUS_METHODS_V2` (:95).

## 93-unit completeness (objective 7)

`build_plan_v2`/`build_units_v2` (`stage3_matrix_v2.py:359-426`) were executed read-only during
this review: **93 units = 8 `acq-rep` + 17 task families × 5 env seeds (85 task units)**;
preregistration lists exactly 18 `unit_families` (= 17 `TASK_FAMILIES` + `acq-rep`, checked by
preflight `unit_families_complete`). Every family is dispatched in `run_task_unit_v2`
(:677-939); an unknown family returns `FAILED` (:939) — no silently skipped condition. Each unit
carries its frozen seeds/probes/blanks from the seed manifest (`stage3_matrix_v2.py:402-425`).
`analyze_v2` (:977-1035) maps families to criteria A/B/C/D/E/E2E without re-deriving or imputing.
Static executability is verified; runtime behaviour of the 93 units is established only by the
authorized execution.

## Provenance (objective 8)

Each attempt is independently reconstructable from: the results header
(`stage3_matrix_v2.py:1138-1146`: protocol id/version/sha256, seed-manifest sha256,
runner_sha256, lock namespace+owner) plus every `attempt_begin` (`protocol_id`,
`protocol_sha256`, `seed_manifest_sha256`, `runner_sha256` via `begin.update(provenance)` :1185;
unit `seeds`, `adapter_instance_id`, `resumes_attempt_id`, `attempt_index`) and the hash-chained
`journal` block, re-verified on ledger load (`attempt_ledger.py:207-214`); the derived `units.json`
view repeats all of it per unit (`attempt_ledger.py:292-323`). Subsystem journals (Icarus) are
chain-verified into `subsystem_journal` (:1204-1219).

## v1 separation (objective 10)

`git status --porcelain` shows no change under `results/m1_stage3/` or `src/m1/stage3_matrix.py`;
v1's last commit remains `e907a95`. `preflight_v2` recomputes every hash in the v1
`FROZEN_PROTOCOL_MANIFEST.json` (`v1_package_immutable`, `stage3_matrix_v2.py:331-342`) and checks
`v1_execution_evidence_present` (:343-344) — both PASS. v2 writes only under
`results/m1_stage3_v2/`; `analyze_v2` reads only the v2 execution dir; no v1 result is counted
toward v2 acceptance.

## Convention vs proven

Proven by this review (static + non-experimental tests): the runner's wiring matches the real
lock/authorization/ledger/substrate APIs; the frozen v2 package and v1 evidence are byte-identical;
the guard is absolute; resume fails closed and never accepts an env hash alone; 93 units are built
and dispatched. **Not proven here:** runtime behaviour of the 93 units (guard firing or not,
retrieval Hz, twin equality at execution time) — 28/28 preflight and these tests prove consistency
and safety of the package, not runtime outcomes; that is exactly what the authorized execution is
for.

## Overall verdict

**READY TO AUTHORIZE.**

- Reviewed runner SHA256: `78b3faa1249e0b9db866d02b21f061e81aae1bca86a3b7eb1f4f965d3bd45a0f`
  (recomputed, matches required).
- Freeze-pinned v2 files: all 4 unchanged. prereg `92da560d…8444e`, seed manifest
  `302cdc3c…ac96a` unchanged. v1 package immutable with execution evidence present.
- Explicit limitations (non-blocking): (1) runtime validation of the 93 units occurs only via the
  authorized execution; (2) F6 recovery is exact at substrate call boundaries — Icarus weights are
  hash-verified on import, ALS session state is restored exactly over deterministically rebuilt
  (weight-frozen) ALS parameters; a `StatefulStepper`-style carried membrane potential is not used
  and would not survive; the ALS `_live_handle` is process-local and non-authoritative.

Stopping here as instructed: no authorization record was created and Gate 2 v2 was not executed.

