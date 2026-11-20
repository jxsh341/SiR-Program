# SiR Research Dossier — Integration Evidence (WP3 dossier, read-only)

**Evidence-layer rule:** reference-implementation evidence, real-ALS evidence, real-Icarus
evidence, coordinator-level evidence and integrated-system evidence are **kept separate**; they
are never combined into a single claim of intelligence. The Stage 3 v2 execution is **active** —
its live outputs, attempt ledger and execution directory are not inspected here and its outcome is
not inferred or reported. v1 results are **historical evidence only**.

## 1. M1 implementation history (Hybrid prototype)

Environment (`environment.py`: deterministic GridFetch, key→door→resource→goal, ground-truth
`state_hash()`, controlled obstacle + perturbation hooks), coordinator (`coordinator.py`: nine
stages, bounded loops), planner (`planner.py`), cognitive state (`state.py`), hash-chained journal
(`journal.py`), atomic persistence (`persistence.py`), port contracts (`ports.py`), reference
ports (`reference.py`), real ALS port (`real_als.py`), real Icarus port (`real_icarus.py` +
`location_mapping.py` pinned to `8a757c7`), evaluation/scorer (`evaluation.py`), experiment matrix
(`experiment.py`), resume worker (`resume_worker.py`, plus the v2 real-substrate
`stage3_resume_v2.py`), and the Stage 3 runners (`stage3_matrix.py` v1, `stage3_matrix_v2.py`).
Evolution: reference adapters (CI/loop testing) → real ALS live inspection + checkpoint inspection
(Stage 2) → real Icarus ICA-M1-1 location mapping + per-cue acquire/retrieve (Stage 2) → frozen
Stage 3 real-substrate programme (v1 executed, v2 designed/frozen).

## 2. Integration evidence by layer

### Layer 1 — Reference-substrate loop evidence (not substrate competence)
`prototypes/results/m1_experiment.json` (re-run ALL PASSED): criteria A–E PASS 5/5 with
discriminating negative controls (memory-disabled, shuffled-cue, learning-disabled,
planning-disabled, random-policy all fail where they should), impossible-task PASS
(`docs/M1_IMPLEMENTATION_STATUS.md`, `docs/M1_IMPOSSIBLE_TASK_SPECIFICATION.md`). Full suite
182 passed / 2 skipped at that point. **Establishes coordinator control-flow correctness only.**

### Layer 2 — Real ALS subsystem evidence
Real ALS port in the loop (`tests/test_m1_real_als.py`); checkpoint inspection via the delivered
`SystemHandle` (step-3200 checkpoint) and **live-session snapshot inspection
ALS-M1-LIVE-INSPECT/1.0** (`real_als.py`: capture at each stage-2 boundary, staleness-labelled,
read-only verified by digest invariance + uninspected-twin equivalence; 6 contract tests PASS) —
`docs/M1_ALS_LIVE_INSPECTION_INTEGRATION.md`, `docs/M1_ALS_LIVE_INSPECTION_CONTRACT_TESTS.md`,
commits `55d7086`/`f901870`, Stage 2 `1c526b8`. ALS state is labelled non-authoritative for
progress (progress probe = correlate, not cause).

### Layer 3 — Real Icarus subsystem evidence
Contract probe **PASS, n=1**, preregistered before the run (commit `7d4541b`,
`docs/M1_ICARUS_CONTRACT_PROBE.md`, artefacts `prototypes/results/m1_real_icarus_probe.{json,log}`):
real `fly/api.py` v1.1.0 on the run-007 snapshot — acquire registered a 25-edge footprint
(`assoc_43313db60de5`), cue-only readout 0.0 → 83.0 Hz vs the frozen 41.5 Hz threshold, retained
across 5 blank trials with weight hash unchanged, guard never fired. Bounded component capability
only; n=8 replication proposed/reviewed but **not executed** (raw n=8 JSONs unrecoverable,
authorization unresolved — not promoted). ICA-M1-1 location mapping integrated (Stage 2,
`docs/M1_ICARUS_LOCATION_MAPPING_INTEGRATION.md`): deterministic cell→location→cue mapping pinned
to `8a757c7`, real acquire→retrieve→wrong-cue→blank-stability test PASS. Negative results preserved:
whole-sugar_R-as-cue fires the guard (163,356 > 150,000); WP2 P1 negative-acquisition / reversal
negative.

### Layer 4 — Coordinator-level evidence
Cross-process resume equivalence (trajectory + final hash identical to twin;
`tests/test_m1_cross_process_resume.py`) — **coordinator/environment continuity only, no neural
mid-episode recovery claimed**; impossible-task stop-and-report scored 5/5
`GOAL_UNREACHABLE` with a same-seed reachable control.

### Layer 5 — Integrated-system evidence
Stage 2 verdict **B — INTEGRATED WITH EXPLICIT LIMITATIONS** (`1c526b8`,
`docs/M1_REAL_SUBSTRATE_QUALIFICATION_STATUS.md`): real ALS + real Icarus inside the loop with
journalled, owner-labelled state — but the full 5-criterion matrix on real substrates has **never
passed**; v1 Stage 3 (below) failed qualification. No integrated-system capability claim is made.

## 3. Stage 1 and Stage 2 history

- **Stage 1** (`9c36cd5`, `docs/M1_STAGE1_COMPLETION_REPORT.md`): **READY WITH EXPLICIT BLOCKERS** —
  Icarus contract probe PASS (n=1), ALS inspection integrated, impossible-task spec frozen; blockers:
  location→cue mapping unproven (later resolved at n=1 by ICA-M1-1), n=1 probe, no ALS live-session
  API (delivered in Stage 2), no full neural-simulation recovery claimed.
- **Stage 2** (`1c526b8`, `docs/M1_STAGE2_PROGRESS_REPORT.md`): verdict **B** — ALS live inspection
  (ALS-M1-LIVE-INSPECT/1.0) + ICA-M1-1 mapping integrated and tested on real substrates; reference
  matrix re-run all PASS; explicit limitations preserved (no Level 2 claim).

## 4. Stage 3 experimental programme — design evolution v1 → v2 (evidence kept separate)

- **v1 (historical evidence, immutable):** frozen protocol `M1-STAGE3-GATE1` v1.0.0
  (`results/m1_stage3/`), authorized 2026-11-12, executed under commit `e907a95` (48 units):
  **NOT QUALIFIED** — acquisition 0/8 (post-probe 0.0 Hz vs 41.5 Hz; identical footprints), task
  matrix 0/5 on substrate-wired arms while substrate-free controls passed 5/5
  (CONTROL_NOT_DISCRIMINATING); root causes RC1 (empty `drive_body_ids` → cue-only stimulation, no
  drive port), RC2 (`present_cue` forbidden while the coordinator calls it every step), RC3 (eight
  preregistered elements unmaterialized). Evidence complete and verifiable (48/48 journals). Verdict
  stands as historical negative evidence: `docs/M1_STAGE3_EXECUTION_COMPLETION_REPORT.md`.
- **v2 (separate design layer):** frozen protocol `M1-STAGE3-GATE2` v2.0.0
  (`results/m1_stage3_v2/`, prereg `92da560d…`, seeds `302cdc3c…`) — 93 units across 18 families,
  characterized acquisition path (2-body GNG521 cue + 17-body sugar_R drive @200 Hz) with the
  guard still absolute, read-only `present_cue` permitted + guarded acquire only, all protocol
  elements materialized. Runner `src/m1/stage3_matrix_v2.py` (`78b3faa1…`) passed: independent
  review (`docs/M1_STAGE3_GATE2_V2_INDEPENDENT_REVIEW.md`), remediation of V2-F1…F8
  (`docs/M1_STAGE3_GATE2_V2_REMEDIATION_REPORT.md`), final independent review **READY TO
  AUTHORIZE** (`docs/M1_STAGE3_GATE2_V2_FINAL_INDEPENDENT_REVIEW.md`), post-execution framework WP7
  (4 docs). Execution was authorized by the project owner on 2026-11-13 against the reviewed runner
  hash (external record `authorization/gate2_v2_authorization_2026-11-13.json`) and is **currently
  active**; per the dossier restriction its live outputs are not inspected and its outcome is not
  inferred here. v2 will be judged only against its own preregistered acceptance criteria; v1
  results are never counted toward v2.
