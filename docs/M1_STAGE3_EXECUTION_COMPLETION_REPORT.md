# M1 Stage 3 — Execution Completion Report (Gate 2, real substrates)

**Scope of this report:** the execution of the frozen Stage 3 protocol under an explicit human authorization. **It is not a declaration that SiR has surpassed M1.** The frozen acceptance criteria were **not** met; the evidence is reported as obtained, with the failures preserved and diagnosed.

---

## A. Execution provenance

| item | value |
|---|---|
| Authorization record | `C:\Users\user\SIR program\authorization\gate2_authorization_2026-11-12.json` (absolute, outside the frozen outdir) |
| Authorization record SHA256 | `354922bc44637e0a094f3c7341cb8ad45ed117a21f17a456e60e120c4a1d15c4` |
| Authorization provenance | Human approval by the **SiR project owner** in conversation on **12 November 2026**, following the final independent safety review (`f9685a7`, all five questions PASS). The runner validates the record's self-consistency; it did not and cannot supply the human approval. |
| Permitted scope (verified against the frozen manifest) | `M1-STAGE3-GATE1:1.0.0:stage3-full-matrix` |
| Runner SHA256 (executed) | `0684ddc6f6a03128402be58fcbbc1439e9a488f9f7d754ba35039206537a0a36` — identical to the authorized hash; the runner was not modified during or after execution |
| Preregistration SHA256 | `719a8130f6a4f8d40315d5a38701bcbc960b8e428eb9368902016e1c9043318f` (unchanged) |
| Seed-manifest SHA256 | `7c735b915e73110d5e5fb7a713c7bb724b8c43181c2bf6a0f5c082bc1eda14f6` (unchanged) |
| Starting Git commit | `f9685a7` (final independent review) — working tree clean before execution |
| Execution window | 2026-11-12T19:02:36.616Z → 2026-11-12T19:14:48.853Z (≈12 min 12 s) |
| Command executed | frozen manifest command + the runner's mandatory authorization argument:<br>`python -m src.m1.stage3_matrix --prereg results/m1_stage3/preregistration.json --expect-prereg-sha256 719a8130…43318f --seeds results/m1_stage3/seed_manifest.json --out results/m1_stage3/execution --authorization "C:/Users/user/SIR program/authorization/gate2_authorization_2026-11-12.json"` |
| Pre-execution checks | preflight 16/16 PASS · authorization 16/16 PASS · `FREEZE_INTACT=True` · `execution_authorized` still `false` in the frozen preregistration · ALS `f901870` clean · Icarus `8a757c7` clean |
| Environment fingerprint | Windows-10-10.0.26300-SP0 · Python 3.11.15 · torch 2.15.0+cpu (CPU-only) — identical to the preregistered `environment_fingerprint` |
| Namespace lock | `32a72acecb1eb7cb`; events `acquire_attempt → acquired → released`; owner pid 34864 @ LAPTOP-6P57DAS7; held for the whole run; released at finalization |
| Output | `results/m1_stage3/execution/` — `attempts.jsonl` (append-only ledger, 96 events), `units.json` (derived view), `stage3_results.json` (machine-readable), `analysis_results.json` (statistical analysis) |

**Artefact integrity:** 48/48 attempt journal blocks independently verify against their hash chains; 18/18 subsystem journal blocks verify; 48 unique attempt ids; no torn line; no duplicate/conflicting records; no interruption, no exclusion, no guard event; no unit was discarded.

---

## B. Experimental results

### B.1 Acquisition (8 independent reps, real Icarus substrate, per-cue path)

| rep | status | pre-probe Hz | post-probe Hz | wrong-cue Hz | threshold | association / footprint |
|---|---|---|---|---|---|---|
| acq-rep0…acq-rep7 (all 8) | **FAILED** | 0.0 | **0.0** | 0.0 | 41.5 | `assoc_3c080c9c1aab` / `3c080c9c1aab…` — **identical in all 8 reps** |

- **Acquisition success: 0/8**, Clopper–Pearson 95% CI **[0.000, 0.369]** (n=8, 8 distinct seed bases 4_000_000+).
- Guard events: **0**. No spike-count pressure was applied (see B.4 RC1).
- The substrate returned an association id and a footprint for every rep, but the MN9_L readout after acquisition stayed at **0.0 Hz**, i.e. below the frozen 41.5 Hz retrieval threshold in 8/8 reps.

### B.2 Task matrix (5 env seeds per condition, real ALS + real Icarus)

| condition | completed | proportion (CP 95% CI) | outcome |
|---|---|---|---|
| full | **0/5** | 0.000 [0.000, 0.522] | all units failed at step 1: `SafetyViolation: entry point 'present_cue' is forbidden by the frozen protocol (full-drive path)` |
| memory_disabled | **5/5** | 1.000 [0.478, 1.000] | objective complete; 12–21 steps; 0 errors; journal chains valid |
| learning_disabled | **0/5** | 0.000 [0.000, 0.522] | same `present_cue` SafetyViolation (vacuous failure — no episode ran) |
| planning_disabled | **0/5** | 0.000 [0.000, 0.522] | same (vacuous) |
| random_policy | **0/5** | 0.000 [0.000, 0.522] | same (vacuous) |
| als_only | **0/5** | 0.000 [0.000, 0.522] | same (vacuous) |
| icarus_only | **0/5** | 0.000 [0.000, 0.522] | same (vacuous) |
| stateless | **5/5** | 1.000 [0.478, 1.000] | objective complete; **identical step counts to memory_disabled** (15/18/12/21/18) |

Per-seed outcomes, state hashes, replan counts, obstacle/perturbation counts, error codes and journal chains are in `results/m1_stage3/execution/analysis_results.json` (`raw_units`) and `units.json`.

### B.3 Negative controls and control discrimination (frozen rule: a passing negative control ⇒ INCONCLUSIVE)

| control | criterion | result | interpretation |
|---|---|---|---|
| memory_disabled | A | **5/5 completed** | **CONTROL_NOT_DISCRIMINATING → INCONCLUSIVE** |
| stateless | E2E | **5/5 completed** | **CONTROL_NOT_DISCRIMINATING → INCONCLUSIVE** |
| learning_disabled | D | 0/5 | vacuous — no episode executed; **not** interpretable as discrimination |
| planning_disabled | B/C | 0/5 | vacuous — no episode executed |
| random_policy | B | 0/5 | vacuous — no episode executed |
| als_only / icarus_only | E2E | 0/5 | vacuous — no episode executed |

### B.4 Deviations, missing evidence and root causes

**RC1 — the frozen per-cue-only acquisition path cannot produce the frozen retrieval threshold.**
`RealIcarusAssociativeMemory.acquire_location` drives with `drive_body_ids=self.drive_body_ids`, and the Stage 3 runner constructs the adapter with the constructor default `drive_body_ids=()`; in `fly/api.py:415-416` a drive stimulus port is only added **if** `drive_body_ids` is non-empty. The cue-only stimulation therefore yields no MN9_L response: post-probe readout 0.0 Hz in 8/8 reps. The characterized Icarus regime (`docs/ICA_M1_LOCATION_ASSOCIATION_PROTOCOL.md`, artefact `fly-cognition/results/ica_m1/association.json`) acquired with `drive=sugar_R (17 bodies)` and produced **84.0 Hz, retrieved=true, verdict DEMONSTRATED**. The frozen Stage 3 protocol forbids exactly that path (`full_drive_acquisition: "FORBIDDEN — triggers the stability guard (Stage 1: 163356 > 150000)"`). Consequence: the restriction removes the only characterized acquisition condition, so the ≥41.5 Hz endpoint is unreachable under the frozen restrictions. Further, the persisted association id and footprint hash are **byte-identical across all 8 reps** despite 8 distinct seed bases, i.e. no seed-dependent learning occurred; the 8 reps are not 8 independent learning outcomes in the evidentiary sense.

**RC2 — the frozen runner's Icarus allowlist forbids an entry point the frozen coordinator calls.**
`src/m1/coordinator.py:285` calls `self.associative_memory.present_cue(...)` on every step whenever an associative memory is attached, but the Stage 3 guard (`src/m1/stage3_matrix.py:98,284-297`) lists `present_cue` among `FORBIDDEN_ICARUS_METHODS` and raises `SafetyViolation`. Every one of the 30 task units in the six substrate-wired conditions therefore failed at step 1 before any episode ran. Only the two conditions without an associative-memory adapter (`memory_disabled`, `stateless`) could execute, and both solved the task with the objective-revealed resource location.

**RC3 — eight required protocol elements were never materialized as units.** The frozen runner builds 8 acquisition reps + (8 conditions × 5 env seeds) = 48 units; the following preregistered elements have no corresponding unit and therefore produced no evidence: A's T1→T2 cross-session retrieval and shuffled-cue / observation-only controls; B's perturbed-intermediate probe; D's retention blanks (5 per rep) and before/after learning probe; E's kill/checkpoint/resume twin pairs and the impossible variant; E2E's single integrated composite run. (`plan["task"]["t2_variants"]`, `["resume"]`, `["perturbation"]`, `["impossible"]` and `acquisition["retention_blank_reps"]` are carried in the plan but never turned into units by the frozen runner.)

**RC4 — the executed task does not discriminate memory.** `stateless` (no ALS, no Icarus, pure coordinator) completed 5/5 with step counts identical to `memory_disabled`. `n_obstacle_injections = 0` and `n_perturbations = 0` in all 10 completed units, so criterion C's obstacle-and-replan procedure was never exercised.

**RC5 — partial substrate-response fidelity.** The frozen runner persists a subset of the substrate's responses (readout Hz, association id, footprint hash) in the attempt outcome and the probe calls in the subsystem journal, but not the full substrate response dict (`association_registered`, `classification`, `confidence`, `weight_hash`, innate baseline, spike counts). The evidence above therefore rests on the persisted subset.

---

## C. Scientific interpretation

**1. Coordinator-level capability (the only positive result).** The coordinator alone completed the GridFetch dependency chain (key → door → resource → deliver) in 5/5 seeds in the `stateless` arm and 5/5 in `memory_disabled`, with 12–21 env-verified steps, 0 errors and valid journal chains. This is exactly the attribution the protocol demands for criterion B (OD-4a: a **coordinator** result). It is evidence about the coordinator's planning/execution logic over a seeded grid world — nothing more.

**2. ALS-specific contributions: none evidenced.** The learning-enabled arms never ran a single episode step (RC2), and no ALS learning signal, before/after probe or weight/footprint change attributable to ALS was recorded. The ALS adapter was constructed from the frozen seed manifest and the delivered `seed_000/checkpoint.pt` (step 3200), but no ALS-specific behavioural change was observed. **No ALS contribution may be claimed from this run.**

**3. Icarus-specific contributions: none evidenced.** No MN9_L retrieval occurred in any unit (0.0 Hz in all 8 acquisition reps; the substrate-wired task arms never reached a probe). The 41.5 Hz criterion was never met, so no Icarus retrieval claim is supported, and the per-cue-only path is demonstrably not a substitute for the characterized drive-based regime.

**4. Integrated system-level result: not established.** The integrated `full` arm failed 5/5 before the first step; no integrated run was executed; the frozen E2E comparison (full > ALS-only, Icarus-only, stateless) could not be formed because the `full` arm is missing and the two surviving arms both complete the task without any substrate.

**5. Boundaries.** Nothing here supports claims of general reasoning, general memory, generalization beyond the seeded GridFetch family and the GNG521-class cue regime, AGI, or frontier intelligence. The results are bounded, negative-or-inconclusive for the substrate claims, and positive only for coordinator-level task execution. **Level 2 (Unified Cognitive Prototype) is not achieved by this run.**

---

## D. Final verdict

### D.1 Criterion-by-criterion

| criterion | frozen acceptance | observed | verdict |
|---|---|---|---|
| **A — integrated memory** | ≥4/5 task seeds correct AND memory-disabled ≤1/5 AND shuffled-cue ≤1/5; acquisition success over 8 reps | acquisition 0/8 [0.000, 0.369]; task arm 0/5; memory-disabled 5/5 (control passes → CONTROL_NOT_DISCRIMINATING); shuffled-cue not executed | **FAIL** (acceptance not met; additionally INCONCLUSIVE by control non-discrimination) |
| **B — multi-step reasoning** | 5/5 chains complete AND 5/5 perturbed probes change later action | chain completed 5/5 in the two substrate-free arms only; substrate-wired arm 0/5; perturbation probes not executed | **INCONCLUSIVE / acceptance not met** (the only positive evidence is coordinator-level) |
| **C — goal-directed planning** | 5/5 succeed despite obstacle; replan count ∈ [1,3]; planning-disabled fails ≥4/5 | no obstacle was injected in any executed unit (0/10 completed units); replans = 0; planning-enabled main arm 0/5 | **FAIL / not evaluated** (procedure never exercised) |
| **D — adaptive learning** | ≥4/5 task seeds verified change; learning-disabled none in ≥4/5; 8 acquisitions with CP CI | no behavioural change recorded: post-probe 0.0 Hz in 8/8 reps; learning-disabled control vacuous (0 episodes); identical footprints across reps; retention blanks not executed | **FAIL** |
| **E — continuity / recovery** | kill→checkpoint→resume twin equivalence; repeated-action prevention; impossible variant | no twin pairs, no interrupted unit, no impossible variant, no restart-from-scratch control executed | **NOT EVALUATED** |
| **E2E — unified task** | all five criteria in ONE integrated run on 5/5 seeds; full > ALS-only, Icarus-only, stateless in ≥4/5 | no integrated run; full arm 0/5; stateless 5/5 and memory_disabled 5/5 | **INCONCLUSIVE / acceptance not met** |

### D.2 Overall

- **Frozen acceptance criteria met: NO.** No criterion is met; A, C and D fail; B, E and E2E are inconclusive or unevaluated.
- **Stage 3 M1 qualification verdict: NOT QUALIFIED** (execution completed cleanly; the protocol's acceptance thresholds were not met).
- **SiR M1 acceptance: NOT demonstrated.** Level 1 Stage 3 remains unpassed; **Level 2 is not achieved**.
- **What the evidence supports:** (i) the coordinator solves the seeded GridFetch dependency chain without substrates; (ii) the Gate 2 infrastructure executed a real-substrate matrix end-to-end with verifiable, append-only, tamper-evident evidence — 48/48 attempts, 48/48 journals verified, no discarded unit, no guard event, freeze intact, ALS/Icarus untouched.
- **What remains unproven:** any ALS contribution, any Icarus retrieval under the frozen Stage 3 path, any integrated-system advantage over a substrate-free coordinator, and every criterion element listed in RC3.
- **Root causes are protocol/configuration-level, not data noise:** RC1 (frozen per-cue-only drive vs the characterized sugar_R drive) and RC2 (frozen runner forbids `present_cue`, which the frozen coordinator calls every step) are each sufficient to explain their criterion's outcome, and both are located in frozen artefacts that this assignment was not permitted to modify.
- **Recommended next step (not taken here):** a human decision on how to reconcile the frozen Stage 3 path with the characterized Icarus regime and the coordinator's memory interface — i.e. a protocol/runner amendment with its own independent review — before any re-execution. No re-run, replacement repetition or post-hoc protocol change was performed under this authorization.

---

### Artefact index

| artefact | path |
|---|---|
| Authorization record | `authorization/gate2_authorization_2026-11-12.json` |
| Append-only attempt ledger | `results/m1_stage3/execution/attempts.jsonl` |
| Derived unit view | `results/m1_stage3/execution/units.json` |
| Machine-readable results | `results/m1_stage3/execution/stage3_results.json` |
| Statistical analysis (CP CIs, controls, coverage) | `results/m1_stage3/execution/analysis_results.json` |
| Namespace lock event log | `results/.m1_stage3_locks/32a72acecb1eb7cb.lock_events.jsonl` (runtime state, git-ignored) |
| Execution log | `…/hermes/cache/scratch/final_review/gate2_execution.log` |
