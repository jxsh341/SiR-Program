# M1 Stage 3 Gate 2 v2 — Evidence Audit Checklist (WP7)

**Status:** prepared before execution results exist; run it **read-only** against the immutable
artefacts after execution completes. Do not inspect or alter live outputs while the run is
underway. Authoritative evidence = `results/m1_stage3_v2/execution/attempts.jsonl` (append-only);
`units.json` / `stage3_results_v2.json` are derived views rebuilt from the ledger
(`attempt_ledger.py:292-323`). Frozen package to verify unchanged: the 4 files pinned in
`results/m1_stage3_v2/FROZEN_PROTOCOL_MANIFEST.json`.

Expected matrix: **93 units** = 8 `acq-rep{r}` (r=0..7) + 17 task families × 5 env seeds
(`{family}-seed{env_seed}`); preregistration `unit_families` lists exactly 18 families.

## A. Unit completeness (all 93)
- [ ] `units.json` contains exactly 93 unit ids; the set equals `build_units_v2(plan)` output
      (8 `acq-rep*` + 17 families × 5 seeds; no missing, no extra, no duplicate).
- [ ] Every unit has ≥1 attempt in the ledger; every attempt has an `attempt_begin` and either an
      `attempt_end` or an `attempt_excluded`.
- [ ] Final disposition per unit ∈ {COMPLETED, GUARD_FIRED, FAILED, EXCLUDED}; no unit left
      RUNNING/INTERRUPTED at rest (an open unit means the run ended mid-matrix — record it).
- [ ] Ledger `load()` succeeds (no `CorruptAttemptHistory`): no torn trailing line, no unknown
      event, no duplicate attempt id, no begin after a final/excluded unit, seeds identical across
      attempts of one unit (`attempt_ledger.py:119-227`).

## B. Attempt histories and dispositions
- [ ] `attempt_id` unique; `attempt_index` sequential per unit; resumed attempts carry
      `resumes_attempt_id` and a **fresh** `adapter_instance_id`; `MAX_ATTEMPTS_PER_UNIT`=2 open
      attempts ⇒ EXCLUDED with reason (`stage3_matrix_v2.py:1160-1171`).
- [ ] No attempt begins after the unit reached a FINAL status or was EXCLUDED.
- [ ] Interruption handling: any INTERRUPTED attempt was re-attempted only under `--resume`, as a
      new attempt id with a fresh adapter; KeyboardInterrupt path wrote `attempt_end` status
      INTERRUPTED and the run returned 130 (`stage3_matrix_v2.py:1189-1198`).
- [ ] Per-unit containment: any FAILED/GUARD_FIRED unit has its `attempt_end` + outcome and the
      matrix continued (no abort).

## C. Provenance, journals, hashes
- [ ] Results header (`stage3_results_v2.json`) carries `protocol_id`=`M1-STAGE3-GATE2`,
      `protocol_version`=`2.0.0`, `protocol_sha256`=`92da560d…8444e`, `seed_manifest_sha256`=
      `302cdc3c…ac96a`, `runner_sha256`=`78b3faa1…45a0f`, and lock evidence (namespace, owner).
- [ ] Every `attempt_begin` carries the same provenance trio + `runner_sha256`, the unit's frozen
      `seeds`, `adapter_instance_id`, `resumes_attempt_id` (`stage3_matrix_v2.py:1180-1186`).
- [ ] Every `attempt_end` journal block passes `verify_journal_block` (hash chain re-verified on
      load; `attempt_ledger.py:207-214`); subsystem journals too (`stage3_matrix_v2.py:1204-1219`).
- [ ] Lock: namespace = `namespace_id(protocol_id, prereg_sha, seeds_sha)`; exactly one owner;
      acquire happened before any substrate import; release on every exit path; contention would
      have returned 6 (`stage3_lock.py`, `stage3_matrix_v2.py:1104-1119`).
- [ ] Authorization record (external to the frozen outdir, absolute path) matches runner/prereg/
      seed hashes and the single permitted scope `M1-STAGE3-GATE2:2.0.0:stage3-full-matrix`, and
      `verify_authorization` returns ok for all checks (`stage3_matrix.py:190-247`).

## D. Seeds and adapter identities
- [ ] Each unit's `seeds` equal its frozen allocation in `seed_manifest.json` (acquisition trial
      seeds, probe pre/post, wrong-cue, blanks; env/t2/als seeds) — compare field-by-field.
- [ ] Seed-stream disjointness holds (acquisition/probe/wrong-cue/blank streams never overlap; env,
      ALS, Icarus streams independent; v1 streams 100-104/500000-500004/4_000_000+/4_200_000+/
      4_300_000+ never reused) — recompute from `seed_manifest.json`.
- [ ] Fresh adapter per unit: `adapter_instance_id` unique per attempt (`icarus#<n>@<id>`);
      the Icarus adapter is shared **only** within one T1→T2 unit (by design).

## E. Guard events, exclusions, interruptions, recoveries
- [ ] Guard: `max_spikes_per_trial`=150000 absolute; every acquisition outcome records per-trial
      `trial_spikes`, `max_trial_spikes`, `spike_budget_per_trial`; any GUARD_FIRED unit ⇒ the
      condition FAILs (absolute), reported with spike counts; never overridden.
- [ ] Retention blanks: per acq rep, 5 blanks with `weight_hash_unchanged` true and post-blank
      retrieval still true (A/D endpoint).
- [ ] Retrieval claims: readout ≥41.5 Hz AND `association_registered` AND above innate MN9_L
      baseline; readout alone ⇒ INVALID (innate).
- [ ] Resume-twin units: child `recovery_established` true (env hash match AND both adapters
      restored AND no restore error — Icarus weights hash-verified at import), resumed
      `final_state_hash` == twin `state_hash`, identical T1 footprint, 0 repeated completed
      actions, journal chain valid; otherwise the unit is EXCLUDED, never COMPLETED
      (`stage3_resume_v2.py:65-79`, `stage3_matrix_v2.py:843-866`).
- [ ] EXCLUDED units each carry an `attempt_excluded` event with a reason; excluded reps are never
      replaced or repeated.

## F. Statistics vs the frozen plan
- [ ] Recompute each criterion with `analyze_v2` from the results files; do not trust stored verdicts.
- [ ] Clopper-Pearson exact 95% CI per criterion (`clopper_pearson`, stdlib) — separate CI per
      criterion, no pooling; denominators: acquisitions n=8, resume n=5 twin pairs, task n=5 seeds.
- [ ] Apply the frozen acceptance strings verbatim (framework doc §2); verdicts per framework §3
      (PASS/FAIL/INCONCLUSIVE/NOT EVALUATED) and failure-taxonomy precedence
      (GUARD_FIRED 1 … READOUT_ALONE_CLAIMED 6).
- [ ] Precision boundary respected: threshold verdicts only; no reliability claims (perfect n=8 ⇒
      CP lower 0.631; perfect n=5 ⇒ 0.478).

## G. Package separation
- [ ] All 4 freeze-pinned v2 files still match `FROZEN_PROTOCOL_MANIFEST.json`; prereg/seed hashes
      unchanged; `execution_authorized` still false in the frozen prereg (authorization lives only
      in the external record).
- [ ] v1 package untouched: recompute `results/m1_stage3/FROZEN_PROTOCOL_MANIFEST.json` pinned
      hashes; `results/m1_stage3/execution/` present; **no v1 result counted toward v2 acceptance**.
- [ ] ALS (`f901870`) and Icarus (`8a757c7`) repos untouched; pristine Icarus hash `384406e9278ae0c0`.
- [ ] Environment fingerprint recorded (`environment_fingerprint`: python 3.11.15,
      torch 2.15.0+cpu, numpy 2.4.3, scipy 1.17.1, Windows-10; Icarus-venv deviation noted).

## How to run
Read-only, after execution completes:
`python -m src.m1.stage3_matrix_v2 --preflight-only` (must stay 28/28), then load the ledger and
re-run `analyze_v2` + `clopper_pearson` and check each box above against the JSON artefacts.
Any failed box = an evidence-integrity finding, recorded with file:line and the offending record —
never "repaired" by editing the ledger (append-only).
