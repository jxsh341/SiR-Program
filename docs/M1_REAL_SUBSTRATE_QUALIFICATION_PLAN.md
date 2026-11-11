# M1 — Real-Substrate Qualification Plan (five criteria, attribution-first)

**Status:** PLAN — not executed. The real-substrate matrix has NOT been run; no
criterion below is claimed as met on the real substrates.
**Prerequisite evidence:** reference matrix A–E PASS (loop-level only);
Icarus contract probe PASS n=1 (bounded component capability);
cross-process resume verified (coordinator/environment only).

---

## 0. The open scientific blocker

The M1 task's symbols (a grid location, "the resource is there") must be
mapped onto neural cue populations for Icarus to learn and retrieve them.
WP2: transfer is unproven (P1 NEGATIVE-ACQUISITION, 4/6), reversal fails
(NEGATIVE), and the demonstrated learnability regime is narrow (GNG521-class
cue → sugar drive). **This mapping is research, not wiring** — no plausible
lookup table may be assembled to make a matrix pass.

**Stage 2 update (2026-11-11): the blocker is now resolved at n=1.**
ICA-M1-1 (`fly-cognition@8a757c7`) established the location→cue mapping
experimentally: four cues (GNG521/GNG491/GNG557/GNG610), pairwise cosine and
Jaccard 0.0, within-cue repeatability ≥ 0.9991, all innately silent at MN9_L,
and an exploratory association (L_A, 25 edges, 84.0 Hz vs the frozen 41.5 Hz
threshold, wrong-cue 0.0 Hz, 5/5 blank-trial stability, guard silent).
Hybrid now carries this mapping explicitly (`src/m1/location_mapping.py`,
pinned to the deliverable) — see `docs/M1_ICARUS_LOCATION_MAPPING_INTEGRATION.md`.
**It remains n=1 exploratory:** the n=8 replication is reviewed (8 corrections)
but NOT executed (WP F), so criterion A/D claims on the real substrate stay
conditional on that replication.

## 1. Per-criterion plan

For each criterion: behaviour tested · subsystem responsible · coordinator's
part · interfaces · positive/negative controls · ablations · metrics · seeds ·
verdicts · artefacts.

### A — Integrated memory (ALS working state + Icarus association + coordinator retrieval)

- **Behaviour:** T1 learns the resource location; T2 (fresh episode) retrieves
  it and completes using the memory, without re-exploring.
- **Subsystem:** Icarus owns the *learned association* (synaptic footprint);
  ALS owns *within-episode working state*; the coordinator owns *when to
  retrieve and how to use it*.
- **Interfaces:** `RealIcarusAssociativeMemory.acquire/present_cue/probe`
  over `fly/api.py` v1.1.0; `RealALSWorkingMemory.als_step/inspect_state`.
- **Controls:** memory-disabled (no association registered → T2 must fail);
  shuffled cue (REPLACE the association, not append — appending leaves the
  correct value retrievable and the control measures nothing); learning-disabled.
- **Ablations:** coordinator without retrieval stage; retrieval without ALS
  working memory; mixed path (real ALS + reference Icarus) labelled as mixed.
- **Metrics:** T2 correct 5/5 seeds; controls 0/5; retrieval judged by
  Icarus's own frozen 41.5 Hz threshold, not a Hybrid heuristic.
- **Verdicts:** PASS only if the association contributes *causally* to task
  completion (ablation removes it → T2 fails). INCONCLUSIVE if the
  location→cue mapping cannot be established. FAIL otherwise.
- **Artefacts:** per-seed JSON + journal + weight hashes + footprint sha256.

### B — Multi-step reasoning (dependency chain key → door → resource → deliver)

- **Behaviour:** the coordinator executes the four dependent steps in order and
  recovers from a mid-chain perturbation (lose key).
- **Subsystem:** **the coordinator owns this.** Neither ALS nor Icarus performs
  multi-step reasoning (WP1: ABSENT; WP2: computation only, no compositional
  reasoning). Any claim must be attributed to the coordinator alone.
- **Interfaces:** planner + journal; substrates only carry state.
- **Controls:** planning-disabled (greedy) must fail; random policy must fail.
- **Metrics:** 5/5 chains completed; 5/5 perturbation responses change the plan.
- **Verdicts:** PASS on the coordinator with real substrates in the loop (the
  substrates' presence must not degrade the chain). FAIL/INCONCLUSIVE as scored
  on the reference path.

### C — Goal-directed planning under an obstacle

- **Behaviour:** the route to the resource is blocked after the plan was made;
  the coordinator replans around it and still completes.
- **Subsystem:** coordinator (planning + evaluation loop). The obstacle is an
  environment event; the agent must discover it by collision, never by reading
  ground truth.
- **Controls:** planning-disabled 0/5; random 0/5.
- **Metrics:** 5/5 complete despite the obstacle; ≥1 replan recorded on ≥4/5.
- **Verdicts:** as B.

### D — Adaptive learning (behaviourally verified)

- **Behaviour:** after T1's pickup, an update is applied; the coordinator only
  records it as learning if a before/after probe differs.
- **Subsystem:** Icarus owns the plasticity (its own rule + guard); the
  coordinator owns the verification rule.
- **Controls:** learning-disabled → no probe change → `learning_not_verified`.
- **Metrics:** learning verified 5/5 on the real substrate requires the
  *behavioural* probe (readout_hz) to move, not merely the weight hash.
- **Verdicts:** PASS only with probe-verified behavioural change on the real
  substrate. INCONCLUSIVE if the location→cue mapping fails.

### E — Continuity and self-regulation

- **Behaviour:** interrupt at a step boundary, checkpoint, resume in a NEW
  PROCESS; trajectory and final hash must match the twin; plus the
  impossible-task condition (GOAL_UNREACHABLE, bounded stop, no false success).
- **Subsystem:** coordinator + persistence + journal own this. Substrate
  internal state (ALS RNG, Icarus membrane/RNG) is NOT covered by the current
  evidence and must be labelled separately (see §2).
- **Controls:** the reachable same-seed control must complete (the system must
  not stop whenever a task is hard).
- **Metrics:** resume-identical 5/5; final hash match 5/5; 0 repeated completed
  actions; impossible 5/5 with reason codes.
- **Verdicts:** coordinator-level continuity PASS (already verified
  cross-process); full neural-simulation recovery is a SEPARATE claim, not
  covered here.

## 2. Required experimental distinctions (kept separate in every artefact)

| state | owner | evidence status |
|---|---|---|
| coordinator persistent state | Hybrid | verified (cross-process) |
| ALS working state | ALS | within-episode only; not persistent memory |
| Icarus learned associations | Icarus | contract probe PASS n=1; task-level mapping unproven |
| environment state | Hybrid env | ground truth for the scorer only |
| execution journal | Hybrid | hash-chained, verified |
| RNG / replay state | each substrate | not covered by current resume evidence |

Also distinct: state restoration ≠ behavioural equivalence ≠ cross-process
task-boundary recovery ≠ full neural simulation recovery.

## 3. Execution protocol for the real matrix

1. Preregister the matrix (criteria, controls, seeds, thresholds) in a doc
   committed BEFORE the run; thresholds frozen.
2. Run each condition in the substrate's own pinned venv, in the background,
   with notification; keep the reference path for fast iteration.
3. Judge every retrieval by the substrate's own frozen criterion.
4. Report per-condition numbers with the substrate label (`reference` /
   `real` / `mixed`), and state which criteria remain unmet.
5. Never edit the preregistration to fit a result; a new configuration is a
   new preregistered condition.

## 4. Seeds and sample size

Seeds 0–4 (5 seeds) for the loop-level conditions, matching the reference
matrix so the two are comparable. For any real-substrate learning claim,
propose n=8 independent repetitions for review before running (the
convention WP2's P2 confirm used); do not run it without approval.

## 5. Artefacts per run

`prototypes/results/*.json` (machine-readable), run logs, journals, weight
hashes, footprint sha256s, and the docs listed in the Stage 1 assignment.

## 6. Stage 2 additions (2026-11-11)

- **ALS live inspection (ALS-M1-LIVE-INSPECT/1.0)** is integrated into
  `real_als.py` and the coordinator's stage 2: a frozen snapshot is captured at
  every stage-2 boundary, queried (`summary`/`availability`/`state_digest` +
  one deliberately unsupported query), staleness-labelled, and journalled with
  contract version, session id, captured execution version, parameter digest,
  boundary, task position and env hash. Read-only behaviour is verified
  against the real model (digest invariance + uninspected-twin equivalence).
  See `docs/M1_ALS_LIVE_INSPECTION_INTEGRATION.md` and
  `docs/M1_ALS_LIVE_INSPECTION_CONTRACT_TESTS.md`.
- **Icarus location retrieval** is integrated into stage 3: the resource cell
  resolves through the ICA-M1-1 mapping to its cue, the cue is presented via
  the real `fly/api.py`, and the readout is judged by the frozen 41.5 Hz
  threshold **together with** association-registration and innate-baseline
  checks. Location identity comes from the cue/association id, not the
  readout. Journalled as `icarus_retrieval`.
- **Authorization gates (unchanged and now explicit):** the full real-substrate
  matrix is prepared but NOT executed; it requires (1) explicit user
  authorization, and (2) for any acquisition-replication claim, the Icarus
  agent's corrected n=8 protocol (WP F) plus a separate authorization.
- Seeds for the qualification matrix: 4_000_000+ (disjoint from the Stage 1
  probe 1_000_000+, Icarus n=1 3_300_000+, Stage 2 real test 3_500_000/3_600_000+).
  Clopper–Pearson CIs for proportions, config+NumPy fingerprint, and a
  seed-disjointness assertion are required in every report (per the Icarus
  n=8 review).
