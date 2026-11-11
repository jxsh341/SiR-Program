# M1 Implementation Status — Hybrid side

**Date:** 2026-11-11 · **Owner:** Hybrid Integration Prototype agent
**Authority:** the WP3 assignment said "do not begin implementation during this
work package". The user asked for the Hybrid-side blockers to be worked on, so
implementation has started on the Hybrid side only. Neither ALS nor Icarus was
touched. **M1 is not achieved, and nothing here claims it is.**

---

## 1. What is built (`src/m1/`)

| module | what it is | spec section |
|---|---|---|
| `environment.py` | `M1-GRIDFETCH`: deterministic grid world, constrained action space, ground truth + `state_hash()`, event log, controlled obstacle, perturbation hook | CTR-ENV-1 |
| `journal.py` | the authoritative append-only, hash-chained execution journal (tamper-evident) | state model |
| `state.py` | `cognitive_state.v1` (working memory / persistent refs / plan / conflicts / uncertainty) | state model |
| `ports.py` | the two subsystem contracts as structural Protocols (ALS working memory, Icarus associative memory) | CTR-COORD-* |
| `reference.py` | REFERENCE implementations of both ports, for CI and loop testing | — |
| `real_icarus.py` | the same port against the real `fly/api.py` v1.1.0 (`acquire` / `present_cue` / `erase`) | CTR-COORD-ICA-1 |
| `real_als.py` | the same port against the real ALS `GraphTemporalModel` (step / inspect / capture / restore / probe) | CTR-COORD-ALS-1 |
| `scenario.py` | the deterministic scenario rules, shared by the in-process and cross-process runners | experiment spec |
| `resume_worker.py` | the cross-process resume entry point | CTR-PERSIST-1 |
| `planner.py` | the coordinator's explicit dependent-step planner (BFS + dependency order) | architecture §4 |
| `coordinator.py` | the nine-stage loop with bounded feedback loops and the learning-verification rule | architecture §3–4 |
| `persistence.py` | the atomic, content-hashed checkpoint store | CTR-PERSIST-1 |
| `evaluation.py` | the independent scorer (ground truth only) + the learning probe | CTR-EVAL-1 |
| `experiment.py` | the 7-condition matrix and the preregistered criterion scoring | experiment spec |
| `real_probe.py` | the real-substrate contract probe (separately labelled) | — |

Tests: `tests/test_m1_scaffold.py` (21), `tests/test_m1_real_als.py` (3),
`tests/test_m1_als_inspection.py` (5), `tests/test_m1_real_icarus.py` (2, opt-in),
`tests/test_m1_cross_process_resume.py` (1), `tests/test_m1_impossible_task.py` (11).
**Full suite: 182 passed, 2 skipped** (the real-Icarus tests skip unless
`M1_REAL_TESTS=1`; the pre-existing suite was 141).

## 2. What the reference-substrate run shows — and what it does NOT

`python -m src.m1.experiment` → `prototypes/results/m1_experiment.json`.

| criterion | result | observed |
|---|---|---|
| A integrated memory | PASS | full T2 5/5 correct · memory-disabled 0/5 · shuffled-cue 0/5 |
| B multi-step reasoning | PASS | 5/5 dependency chains · 5/5 perturbation responses (plan changed) |
| C goal-directed planning | PASS | full 5/5 despite the obstacle · planning-disabled 0/5 · random 0/5 · 1 re-plan on 4/5 seeds |
| D adaptive learning | PASS | learning verified 5/5 · learning-disabled 0/5 |
| E continuity and self-regulation | PASS | resume-identical 5/5 · final world hash identical 5/5 · 0 repeated completed actions · journal chain valid 5/5 |

**This is loop-level evidence only.** The substrate here is the REFERENCE port.
It demonstrates that the coordinator's control flow, planning, memory use,
obstacle handling, learning verification and resume equivalence are correct and
that the control conditions actually discriminate (memory-disabled, shuffled-cue,
learning-disabled, planning-disabled and random all fail where they should).
It establishes **nothing** about ALS or Icarus competence.

## 3. Defects found and fixed during the build (all caught by the harness)

1. The closed door cell was impassable, so the agent could never reach it to
   open it — the key is now used from an adjacent cell.
2. The planner read the *true* grid, so it saw the obstacle before hitting it.
   The coordinator now plans over `env.known_grid()` (the agent's map) and
   discovers obstacles by hitting them, which is what makes the
   evaluation → planning loop real.
3. The controlled obstacle could land on the only passage into the lower half,
   sealing the region. `route_obstacle_cell` now selects a cell the agent can
   route around; the sealed-region case is a separate "impossible task"
   experiment, which the environment supports.
4. The T2 negative control *added* a wrong association instead of replacing the
   right one, so the shuffled-cue control passed when it should have failed.
5. The criterion-C scorer asserted the wrong inequality (it required
   planning-disabled to succeed).
6. The "repeated completed action" detector counted any repeated op, so
   picking the key and picking the resource looked like a repeat; it now keys on
   (op, position) and only counts completing ops.
7. The resume experiment stored the checkpoint *after* the twin had finished,
   so the resumed run started from a completed world and did nothing. The
   checkpoint is now taken at the interruption boundary, and the resumed
   trajectory is compared with the twin's post-interruption trajectory.
8. The `random_policy` condition was not actually random (it fell through to
   the greedy policy). It is now a separate coordinator class.

## 4. What is still missing for M1

| item | status |
|---|---|
| **Real-substrate condition matrix** (the five criteria on the real ALS + real Icarus) | **NOT DONE — prepared, gated on explicit user authorization** (plan `docs/M1_REAL_SUBSTRATE_QUALIFICATION_PLAN.md` §6). The Stage 1 scientific blocker (REQ-ICA-M1-1, location→cue mapping) is now resolved at n=1 by ICA-M1-1 (`8a757c7`) and integrated in Hybrid; the n=8 replication is reviewed but NOT executed (WP F) |
| **Real Icarus contract probe** | **DONE — PASS, n=1** (preregistered commit `7d4541b`): acquire → 25-edge footprint → cue-only readout 0.0 → 83.0 Hz vs the frozen 41.5 Hz threshold; retained across 5 blank trials with the weight hash unchanged; guard never fired. Bounded component capability only. n=8 protocol proposed for review, NOT executed. `docs/M1_ICARUS_CONTRACT_PROBE.md` |
| **ICA-M1-1 location mapping integration** | **DONE (Stage 2)** — `src/m1/location_mapping.py` pinned to `8a757c7` (four cues, innate 0.0 Hz, separability 0.0 pairwise); `retrieve_location` on the real port; coordinator stage 3 journalled; real-substrate acquire→retrieve→wrong-cue→blank-stability test PASS. n=1 exploratory. `docs/M1_ICARUS_LOCATION_MAPPING_INTEGRATION.md` |
| **Real ALS port inside the loop** | **DONE** — `src/m1/real_als.py`, full episode with the real ALS, `authoritative_for_progress=False`. Checkpoint inspection via `SystemHandle` (step 3200) plus **live-session snapshot inspection (ALS-M1-LIVE-INSPECT/1.0) integrated (Stage 2)**: capture at each stage-2 boundary, staleness-labelled, read-only verified (digest invariance + uninspected-twin equivalence), 6 real-substrate contract tests PASS. `docs/M1_ALS_LIVE_INSPECTION_INTEGRATION.md`, `docs/M1_ALS_LIVE_INSPECTION_CONTRACT_TESTS.md` |
| **Cross-process resume** | **DONE** — separate process, trajectory + final hash identical to the twin. Coordinator/environment continuity only; no neural-state recovery claimed. |
| **Impossible-task / stop-and-report** | **DONE as a scored condition** — all 5 seeds: `GOAL_UNREACHABLE:resource_unreachable`, no false success, bounded stop, valid journal, same-seed reachable control completes. `docs/M1_IMPOSSIBLE_TASK_SPECIFICATION.md` |
| **Real-substrate T2 with a learned location cue** | mapping integrated (Stage 2); full-matrix execution still gated on authorization + the Icarus n=8 corrected protocol for any replicated-acquisition claim |

## 5. The honest bottom line

The **Hybrid-side blocking work is done**: environment, coordinator, journal,
persistence, contracts, scorer and harness exist, are tested, and the
preregistered control matrix discriminates on every criterion. **Stage 2
(2026-11-11) closed both remaining integration blockers on the Hybrid side:**
ALS live inspection (`ALS-M1-LIVE-INSPECT/1.0`) and the ICA-M1-1 location
mapping are integrated, tested against the real substrates, and journalled
(`docs/M1_STAGE2_PROGRESS_REPORT.md`, verdict **B — integrated with explicit
limitations**, `docs/M1_REAL_SUBSTRATE_QUALIFICATION_STATUS.md`). What
remains is not Hybrid plumbing but (a) the **Icarus n=8 replication** (WP F —
external, not authorized) and (b) **execution of the full real-substrate
matrix**, which is prepared and gated on explicit authorization. The acceptance
criteria in `docs/SIR_M1_ACCEPTANCE_CRITERIA.md` remain **unmet** on the real
substrates; no Level 2 claim is made.
