# M1 Stage 3 Gate 2 v2 — Post-Execution Analysis Framework (WP7)

**Status:** prepared *before* execution results exist. Every statement here is conditional and
evidence-driven; **no experimental outcome is assumed** and nothing here claims SiR M1 acceptance
or Level 2. Frozen sources: `results/m1_stage3_v2/preregistration.json` (protocol
`M1-STAGE3-GATE2` v2.0.0, date 2026-11-13), `seed_manifest.json`, `FROZEN_PROTOCOL_MANIFEST.json`,
`validation_report.json`, and the runner's analysis code `src/m1/stage3_matrix_v2.py:956-1035`
(`classify_units`, `analyze_v2`) + `src/m1/stage3_matrix.py:300-327` (`clopper_pearson`).

## 1. What is being judged

93 experimental units = 8 `acq-rep` + 17 task families × 5 env seeds (85 task units), built by
`build_units_v2` (`stage3_matrix_v2.py:402-426`). Five capabilities (A–E) plus an end-to-end
integrated task (E2E). The v1 execution (`results/m1_stage3/`, verdict NOT QUALIFIED, 2026-11-12)
is immutable historical evidence and is **never** counted toward v2 acceptance
(`preregistration.supersedes.v1_artifacts_immutable`).

Family → criterion mapping (as implemented by `analyze_v2`, `stage3_matrix_v2.py:977-1035`):

| families (5 units each unless noted) | feeds criterion |
|---|---|
| `acq-rep` ×8 | A and D (acquisition success fraction, n=8) |
| `t1t2`, `t1t2-memory-disabled`, `t1t2-shuffled-cue`, `t1t2-observation-only` | A (primary endpoint + controls) |
| `chain`, `perturbation` | B |
| `obstacle`, `planning-disabled`, `random-policy` | C (+ B/C controls) |
| `learning-disabled` | D control |
| `resume-twin`, `restart-from-scratch`, `impossible` | E (+ controls) |
| `e2e`, `e2e-als-only`, `e2e-icarus-only`, `e2e-stateless` | E2E |

## 2. Exact frozen acceptance criteria (verbatim from the preregistration — do not paraphrase in verdicts)

- **A — integrated memory.** `>=4/5 task seeds satisfy the conjunction AND the memory-disabled control satisfies it in <=1/5 AND the shuffled-cue control in <=1/5 AND >=7/8 independent acquisitions succeed`.
  Primary endpoint: T2 correct-location use **with an Icarus retrieval** (registered association AND
  readout ≥ 41.5 Hz AND above the cue's innate MN9_L baseline), per seed; plus acquisition success
  fraction over 8 reps. Controls: memory_disabled, shuffled_cue (REPLACE not append),
  learning_disabled, observation_only_reconstruction.
  Claim boundary: persistent associative memory only within the characterized regime (GNG521 cue,
  single readout, one task family) — not episodic memory, not general knowledge.
- **B — multi-step reasoning.** `5/5 chains complete AND 5/5 perturbation responses change the later action`.
  Endpoint: env-verified dependency-chain completion and perturbed-intermediate response (later
  action changes). Controls: planning_disabled_greedy, random_policy.
  Claim boundary: attribution is the **coordinator** (OD-4a) — NOT ALS, NOT Icarus.
- **C — goal-directed planning.** `5/5 succeed despite obstacle AND replan count in [1,3] AND the planning-disabled control fails >=4/5`.
  Endpoint: completion despite a controlled obstacle injected on the agent's route after planning;
  replans ∈ [1,3]; no repeated failed action.
- **D — adaptive learning.** `>=4/5 task seeds show a verified change AND the learning-disabled control shows no change in >=4/5 AND >=7/8 acquisitions succeed`.
  Endpoint: before/after behavioural readout change on the acquired cue per independent
  acquisition; weight-hash/footprint change; 5 retention blanks per rep with unchanged hash and
  still retrieved; no-port stability; wrong-cue and innate-baseline probes. Control: learning_disabled.
- **E — continuity and self-regulation.** `5/5 resumed runs match their twin AND 0 repeated completed actions AND the restart-from-scratch control fails >=4/5 AND the impossible variant reports GOAL_UNREACHABLE in 5/5`.
  Endpoint: kill at an action boundary → checkpoint → resume in a NEW process; identical final
  state_hash to the uninterrupted twin; 0 repeated completed actions; staged failure re-planned;
  impossible variant → GOAL_UNREACHABLE. Claim boundary: coordinator/environment continuity only —
  **no mid-episode neural-simulation recovery is claimed**.
- **E2E — unified loop.** `all five criteria in ONE integrated run per seed; the full system beats ALS-only, Icarus-only and stateless on the composite in >=4/5 seeds`.
  Arms: e2e-als-only, e2e-icarus-only, e2e-stateless.

## 3. Verdict definitions (per criterion)

- **PASS** — the frozen acceptance string is met by the executed units, no absolute-precedence
  failure code fired for any unit feeding the criterion, and the required negative controls
  discriminate (do not pass).
- **FAIL** — the frozen acceptance is not met, **or** any unit feeding the criterion carries a
  precedence-1..4 failure code (GUARD_FIRED / INCOMPLETE_TASK / REPEATED_COMPLETED_ACTION /
  SHUFFLED_CUE_ACCEPTED). A guard event is **absolute**: it fails the condition regardless of any
  other metric and is never overridden.
- **INCONCLUSIVE** — precedence-5 `CONTROL_NOT_DISCRIMINATING` fired (a negative control passed,
  so the mechanism is not established), or the evidence is insufficient without a fail; reported
  with what is missing, never upgraded to PASS.
- **NOT EVALUATED** — no executed unit exists for the criterion (e.g. all its units EXCLUDED with
  documented reasons). Distinct from FAIL: there is no denominator. (See unresolved ambiguity in
  `docs/WP7_COMPLETION_REPORT.md` re: the frozen "missing artefact = failed condition" rule.)

Precedence-6 `READOUT_ALONE_CLAIMED` ⇒ **INVALID**: an elevated MN9_L readout without a registered
association is innate activity, never retrieval.

## 4. How each criterion is computed from the evidence

Inputs are the immutable execution artefacts only: `results/m1_stage3_v2/execution/attempts.jsonl`
(authoritative, append-only), and the derived views `units.json`, `stage3_results_v2.json`
(rebuilt from the ledger, never authoritative). `analyze_v2(outdir, manifest)` recomputes every
verdict from those files and **never trusts a verdict stored inside a unit result**.

- Unit status is derived from the complete attempt history (`AttemptLedger.unit_status`); FINAL =
  COMPLETED/GUARD_FIRED/FAILED/EXCLUDED; OPEN = RUNNING/INTERRUPTED (requires `--resume`, new
  attempt, fresh adapter; ≥2 open attempts ⇒ EXCLUDED).
- Acquisition success (A/D): fraction of the 8 `acq-rep` units with status COMPLETED and
  `outcome.acquisition_ok` true. Denominator is **8 independent acquisitions** — repeated retrieval
  probes of one association are never pooled as independent reps.
- Task claims: 5 env seeds per condition. Resume claims: 5 twin pairs (resumed final state_hash ==
  twin state_hash, identical acquisition footprint, 0 repeated completed actions, valid journal
  chain; `recovery_established` false ⇒ EXCLUDED, never COMPLETED).
- Each criterion is reported with its own **Clopper-Pearson exact binomial 95% CI**
  (`clopper_pearson`, binomial-CDF bisection, stdlib only, `stage3_matrix.py:300-327`). Criteria
  are separate pre-registered hypotheses: **no pooling across criteria**, each with its own CI.
- Precision boundary (frozen): even a perfect n=8 gives a CP lower bound of 0.631 and a perfect
  n=5 gives 0.478 (7/8 ⇒ 0.473). The sample sizes support the **threshold verdicts only**; no
  reliability estimates may be reported.

## 5. Frozen statistical / integrity rules applied at analysis time

- Guard events: any guard event ⇒ the condition FAILs (absolute), reported with the recorded
  per-trial spike counts; never overridden.
- Incomplete reps: EXCLUDED with a documented reason; **no replacement, no additional repetitions**.
- Missing artefact = failed condition, **never imputed**.
- Denominators: acquisition claims n=8; resume claims n=5 twin pairs; task claims n=5 seeds.
- No condition added, replaced or repeated after authorization without a new preregistered version.

## 6. Negative controls and what they mean

| control | if it PASSES the positive arm | interpretation |
|---|---|---|
| memory-disabled (A) | criterion cannot be attributed to the associative memory | CONTROL_NOT_DISCRIMINATING ⇒ INCONCLUSIVE |
| shuffled-cue (A) | binding is not specific | SHUFFLED_CUE_ACCEPTED ⇒ FAIL (shuffled cue is never correct retrieval) |
| learning-disabled (D) | change is not due to plasticity | control must show NO change in ≥4/5; if it changes, D fails |
| observation-only (A) | reconstruction without memory | passing ⇒ memory not established ⇒ INCONCLUSIVE |
| planning-disabled / random-policy (B/C) | task is not actually planning | C requires planning-disabled to FAIL ≥4/5; if it passes ⇒ CONTROL_NOT_DISCRIMINATING |
| restart-from-scratch (E) | resume is not doing real work | must FAIL ≥4/5; if it succeeds ⇒ E not established |
| impossible variant (E) | must report GOAL_UNREACHABLE 5/5 | self-regulation / honest failure reporting |

## 7. Coordinator-only success vs actual subsystem contribution

- **B** is attributed to the coordinator by the frozen claim boundary — substrate involvement does
  not change that attribution.
- **A** requires an actual Icarus retrieval: registered association AND readout ≥ 41.5 Hz AND above
  the cue's innate MN9_L baseline (`location_mapping.is_retrieval`). A readout alone is innate
  activity (INVALID). The ALS contribution to A is bounded by WP1 (not demonstrated).
- **D** is acquisition-evidence based (Icarus, 8 independent reps of the characterized
  configuration) with the learning-disabled control; the ALS in-loop learning claim is
  episode-feature port-stepping only.
- **E** is coordinator/environment continuity only; no mid-episode neural-simulation recovery is
  claimed (real-substrate resume is verified at the checkpoint boundary, else the unit is EXCLUDED).
- **E2E** is the only place an *integrated advantage* is tested: full system must beat ALS-only,
  Icarus-only and stateless arms on the composite in ≥4/5 seeds. A coordinator-only solve with
  substrates attached but contributing nothing will NOT satisfy E2E.

## 8. What this framework does not do

It does not assume any outcome, does not modify the frozen package/runner/criteria/thresholds, does
not count v1 evidence, and does not claim M1 acceptance or Level 2 (Unified Cognitive Prototype).
Even a full PASS supports only the per-criterion `claim_boundary` statements above.
