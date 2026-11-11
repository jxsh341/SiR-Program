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

Tests: `tests/test_m1_scaffold.py` (21 contract tests), `tests/test_m1_real_als.py` (3),
`tests/test_m1_real_icarus.py` (2, opt-in), `tests/test_m1_cross_process_resume.py` (1).
**Full suite: 166 passed, 2 skipped** (the real-substrate tests skip unless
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
| **Real-substrate condition matrix** (the five criteria on the real ALS + real Icarus) | **NOT DONE.** The task-level mapping from a grid location to a neural cue population is unproven (WP2 P1 NEGATIVE-ACQUISITION; reversal NEGATIVE). This is a research question, not a wiring detail. |
| **Real Icarus contract probe** | `src/m1/real_probe.py` — acquire → present_cue → behavioural change on the real substrate, judged by the substrate's own frozen MN9_L threshold (41.5 Hz). First attempt failed honestly: driving the whole sugar population as the cue tripped Icarus's own stability guard (163,356 spikes > 150,000). The probe now drives the characterized cue population (GNG521 = 2 bodies) with the sugar drive (17 bodies). |
| **Real ALS port inside the loop** | **DONE.** `src/m1/real_als.py` wraps the real `GraphTemporalModel` (through the existing `src/integration/als_real.py` shim) behind the M1 `WorkingMemoryPort`: step / inspect / capture / restore / probe. A full episode runs with the real ALS in the loop (`tests/test_m1_real_als.py`), and the ALS state is explicitly **not** authoritative for progress. |
| **Cross-process resume** | **DONE.** `src/m1/resume_worker.py` restores a checkpoint in a genuinely separate process; `tests/test_m1_cross_process_resume.py` asserts the resumed trajectory and final world hash are identical to the uninterrupted twin's, with the objective retained, the journal chain valid, and no repeated completed action. The scenario rules live in `src/m1/scenario.py` so both processes apply exactly the same protocol — otherwise the comparison would test two different protocols. |
| **The impossible-task / stop-and-report condition** | the environment supports it and the coordinator reports failure within its budget; it is not yet a scored condition in the matrix. |
| **Real-substrate T2 with a learned location cue** | blocked on the location→cue mapping above |

## 5. The honest bottom line

The **Hybrid-side blocking work is done**: environment, coordinator, journal,
persistence, contracts, scorer and harness exist, are tested (162 green), and
the preregistered control matrix discriminates on every criterion. What remains
is not Hybrid plumbing but a **scientific** question that the WP2 audit
predicted: can the real substrate carry a task-relevant cue at all? Until that
is answered, the M1 criteria have been demonstrated for the *loop* and not for
the integrated system, and the acceptance criteria in
`docs/SIR_M1_ACCEPTANCE_CRITERIA.md` remain **unmet** on the real substrates.
