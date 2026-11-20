# SiR Research Dossier — Limitations, Maturity and Roadmap (WP3 dossier, read-only)

**Status:** conditional roadmap. Nothing here prescribes a final architecture before Stage 3 v2
results exist, and no outcome of the active v2 execution is assumed or reported.

## 1. Research limitations — demonstrated / partially demonstrated / unproven

| Challenge | Status | Basis |
|---|---|---|
| Coordinator loop correctness (control flow, planning, controls discriminating) | **Demonstrated (reference substrate)** | reference matrix A–E PASS, `prototypes/results/m1_experiment.json` |
| Real Icarus associative acquire/retain (characterized regime) | **Partially demonstrated — component level, n=1** | probe PASS `7d4541b`; n=8 replication not executed |
| Real ALS working state + inspection in the loop | **Demonstrated as interface/inspection; causal contribution unproven** | Stage 2 verdict B `1c526b8`; progress probe is a correlate (2/8 causal) |
| Task-relevant location→cue mapping on real Icarus | **Partially demonstrated (n=1 regime)** | ICA-M1-1 `8a757c7`, Stage 2 |
| Cross-process continuity | **Demonstrated at coordinator/environment level only** | `test_m1_cross_process_resume.py`; no neural mid-episode recovery claimed |
| Unified memory across tasks/sessions | **Not demonstrated** | episodic/semantic memory unassigned (both audits: ABSENT) |
| Multi-step reasoning on real substrates | **Not demonstrated** | coordinator-only attribution (OD-4a); v1 real-substrate arm 0/5 |
| Adaptive learning contribution of ALS/Icarus in the loop | **Not demonstrated** | v1 failed (RC1/RC2); v2 active, outcome pending |
| Goal-directed planning under obstacle (real substrates) | **Not demonstrated on real substrates** | reference only |
| Reliable continuity incl. real-substrate resume | **Partially** — coordinator/env yes; real-substrate resume = design, fails closed to EXCLUDED if unverifiable | `stage3_resume_v2.py`; v2 pending |
| Self-regulation (honest failure reporting) | **Demonstrated on reference** | impossible-task 5/5 GOAL_UNREACHABLE |
| Integration of specialized substrates | **Partially demonstrated — verdict B with explicit limitations** | `1c526b8` |
| Computational efficiency / scalability | **Not evaluated** | no profiling claims made |
| Reproducibility | **Demonstrated for the harness** (frozen packages, hash-pinned, seed-disjoint, journal chains) | Gate 2 reviews; freeze records |

## 2. Maturity levels and current confirmed level

- **Level 1 — Experimental Integration** (demonstrated subsystem integration + controlled
  experimental coordination): **substantially demonstrated with explicit limitations** (Stage 2
  verdict B). Stage 3 real-substrate qualification is the remaining Level 1 gate and is **in
  progress** (v2 executing).
- **Level 2 — Unified Cognitive Prototype** (integrated memory, reasoning, planning, adaptation
  and continuity in one end-to-end task on real substrates): **NOT achieved.** v1 failed it
  (historical); v2 is designed to test it but its execution is active and its outcome is not
  reported here. Architectural completion or pending experiments never promote SiR to Level 2.
- **Level 3 — Operational SiR**: not started; not claimed.

**Current confirmed maturity: Level 1, with Stage 3 real-substrate qualification pending.**

## 3. Conditional roadmap (keyed to Stage 3 v2 outcomes via `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md`)

- If v2 passes its frozen criteria: record M1 real-substrate qualification **within each
  criterion's claim boundary** only; then pursue Level 2 evidence (integrated E2E advantage over
  ALS-only/Icarus-only/stateless, replicated acquisition, persistent memory beyond the
  coordinator journal, general reasoning) — each as a new preregistered, independently reviewed,
  separately authorized experiment.
- If v2 fails scientifically (protocol ran as frozen, controls discriminate): preserve evidence;
  no re-run under the same authorization; new questions need a new preregistered protocol version.
- If v2 shows an implementation failure (v1-style RC signatures): fix runner/config only →
  re-review → re-authorize against the new runner hash.
- Priority research directions regardless of outcome: unified memory across tasks/sessions;
  cross-task adaptation; multi-step reasoning beyond the coordinator's explicit processor;
  planning/replanning; persistent state; real-substrate recovery boundaries (Icarus equivalence is
  trial/episode-boundary only; full sim state absent by design); self-regulation; operational
  runtime (Level 3); efficiency/scalability measurement.
- Do **not** prescribe a final architecture before Stage 3 results are available.
