# M1 Real-Substrate Qualification — Stage 1 Completion Report

**Date:** 2026-11-11 · **Repo:** Hybrid Integration Prototype only
**Verdict: READY WITH EXPLICIT BLOCKERS.**

Stage 1 completion is **not** M1 acceptance and **not** Level 2 achievement.

---

## 1. Stage 1 completion criteria vs. status

| criterion | status |
|---|---|
| The existing Icarus contract probe has a defensible verdict | **DONE — PASS (n=1).** Preregistered before the run (commit `7d4541b`), five criteria all met: acquire registered a 25-edge footprint; cue-only readout 0.0 → 83.0 Hz vs the frozen 41.5 Hz threshold; 5 blank trials left the weight hash unchanged and retrieval at 83.0 Hz; guard never fired. Bounded component capability only. `docs/M1_ICARUS_CONTRACT_PROBE.md` |
| Real ALS inspection integrated and tested, or a precisely documented external blocker | **DONE.** The delivered `inspection.SystemHandle` (`load`/`summary`/`probe`/`inspect_state`) is wired into the coordinator's inspection pathway through `RealALSWorkingMemory`; 5 tests prove it uses the delivered API, changes neither model state (param hash identical) nor subsequent behaviour (identical next-step state), and documents unsupported queries instead of simulating them. Precise blocker recorded as REQ-ALS-M1-1: the handle is checkpoint-only, not live-session. `docs/M1_ALS_INSPECTION_INTEGRATION.md` |
| The impossible-task condition has a frozen protocol and machine-verifiable scoring | **DONE.** `docs/M1_IMPOSSIBLE_TASK_SPECIFICATION.md` (frozen) + scored `impossible_task` condition: all 5 seeds report `GOAL_UNREACHABLE:resource_unreachable`, no false success, 7–13 steps of a 200 budget, journal chain valid, and the same-seed reachable control completes. One real environment defect found and fixed (seed 2's goal unsealed the pocket). |
| The real-substrate five-criterion qualification plan is documented | **DONE.** `docs/M1_REAL_SUBSTRATE_QUALIFICATION_PLAN.md` — per-criterion behaviour/subsystem/coordinator split, interfaces, controls, ablations, metrics, seeds, pass/fail/inconclusive, artefacts, and the state-ownership distinctions. |
| All test results and experimental changes traceable | **DONE.** 182 passed, 2 skipped; every run writes machine-readable JSON + logs; all changes committed with the defect history in the messages. |
| Outstanding subsystem requirements assigned | **DONE.** `docs/M1_REAL_SUBSTRATE_REQUIREMENTS.md`: REQ-ICA-M1-1/2/3 to the Icarus agent, REQ-ALS-M1-1/2/3 to the ALS agent, two decisions for the project coordinator. |
| No claims exceed the available evidence | **Held.** Reference-substrate results are labelled reference-only; the Icarus PASS is labelled a bounded contract probe at n=1; the cross-process resume is labelled coordinator/environment continuity, not neural-state recovery. |

## 2. Evidence inventory

| artefact | path | label |
|---|---|---|
| reference matrix A–E PASS + impossible_task PASS | `prototypes/results/m1_experiment.json` | **reference-substrate** loop evidence |
| Icarus contract probe PASS (n=1) | `prototypes/results/m1_real_icarus_probe.json` + `.log` | **component contract probe, real Icarus** |
| cross-process resume identical | `tests/test_m1_cross_process_resume.py` | coordinator/environment continuity |
| real ALS in the loop + inspection | `tests/test_m1_real_als.py`, `tests/test_m1_als_inspection.py` | mixed/real-ALS interface evidence |
| full suite | 182 passed, 2 skipped | — |

## 3. Explicit blockers (why not "READY")

1. **The location→neural-cue mapping is unproven** (WP2 P1 NEGATIVE-ACQUISITION,
   reversal NEGATIVE). Until REQ-ICA-M1-1 is answered, the five criteria cannot
   be run on the real Icarus in a task-relevant way. This is a research result
   to report, not a gap to paper over.
2. **The Icarus contract probe is n=1.** The n=8 multi-repetition protocol is
   proposed for review and deliberately NOT executed without approval.
3. **ALS live-session inspection does not exist in the delivered API**
   (REQ-ALS-M1-1); the Hybrid port labels live-state vs checkpoint inspection
   separately.
4. **Full neural-simulation recovery (membrane/RNG) is not claimed** by any
   current evidence; only coordinator/environment cross-process recovery is
   verified.

## 4. What Stage 1 did NOT do

- No change to the existing M1 acceptance criteria or their thresholds.
- No modification of the ALS or Icarus repositories.
- No new neural architectures; no new dependencies.
- No real-substrate five-criterion matrix run.
- No Level 2 claim.

## 5. Verdict

**READY WITH EXPLICIT BLOCKERS** — the Hybrid side is ready to run real-substrate
qualification as soon as the location→cue mapping question (REQ-ICA-M1-1) is
answered and the n=8 protocol is approved. The blockers are scientific/interface
questions assigned to the subsystem agents, not missing Hybrid plumbing.
