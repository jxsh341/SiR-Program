# SIR M1 — Proposed Architecture (WP3)

**Status:** specification for review. Not implemented. No capability claimed here is
asserted to exist today unless the WP1/WP2 audits or the Hybrid register establish it.
**Evidence base:** the completed audits — `Artificial Learning System/artificial_cns/ALS_COGNITIVE_READINESS.md`
(WP1, ALS @ `388e452`, 150 pytest) and `fly-cognition/ICARUS_COGNITIVE_READINESS.md`
(WP2, Icarus @ `7657c5e`, 198 tests) — plus `INTEGRATION_COMPATIBILITY_REGISTER.md`
(Hybrid @ HEAD) and `EXPERIMENT_PROGRAMME.md` (E0 frozen-complete, E1 ready). Every
ownership row below cites one of these. Headline audit bounds carried into the design:
ALS has **no persistent store, no goal representation, no reward-driven action
selection** (reward recorded but unused), and checkpoints omit RNG/env-stream
(episode-boundary resume only, 12/12 @ 1e-6). Icarus checkpoints weights+config+learning
state hash-verified (cross-process, tamper-evident), but full simulation state is
**ABSENT by design** and segmented=continuous is **UNTESTED**, reversal learning
**FAILS** (coincidence waste), transfer is weak (P1 NEGATIVE-ACQUISITION), and
multi-step reasoning is ABSENT.

---

## 1. Design principle

M1 is a **coordinator-centric cognitive loop**: a Hybrid-owned orchestrator drives nine
functional stages, and ALS and Icarus participate only through their *demonstrated*
capabilities, reached through versioned interfaces. The coordinator owns every function
neither subsystem has demonstrated (goals, planning, multi-step processing, evaluation,
execution journal, continuity). This follows the WP3 restriction: a coordinator-owned
capability is legitimate if identified as such; nothing is disguised as an ALS/Icarus
capability.

A second principle, from the B3 review: **the loop must not depend on an unqualified
learning mechanism.** B3 Arm B (surrogate-gradient learning on the context task) is
explicitly unqualified; M1's learning criterion is served by Icarus's *demonstrated*
local-plasticity associative learning, and the coordinator must independently verify
that learning occurred (distinguishing retained knowledge from transient activity)
rather than trusting an update signal.

## 2. Components

| Component | What it is | Demonstrated basis |
|---|---|---|
| **Hybrid coordinator** (in this repository) | Orchestrator + task state + planner + evaluator + execution journal + persistence client | E0/E1 integration evidence; this repo's adapter (`src/integration/`) |
| **ALS** (`Artificial Learning System`, unmodified) | Active working memory, internal-state maintenance/manipulation, state inspection/restoration, adaptive learning across episodes | WP1 DEMONSTRATED items; register rows A1/A2/A4/A6/A7 PASS |
| **Icarus** (`fly-cognition` @ `7657c5e`, unmodified) | Spiking substrate providing learned associative memory: cue-triggered retrieval, selective/graded erasure, learned-state checkpointing | WP2 DEMONSTRATED items; register rows I1–I13 |
| **M1 environment** (new, coordinator-owned, deterministic) | Machine-verifiable task world with ground-truth state, constrained actions, event log | WP3 §7; to be built under a future work package |
| **Persistence layer** | Versioned checkpoint store for coordinator state, execution journal, and Icarus learned-state snapshots | Icarus `from_snapshot()` demonstrated (I9); coordinator store is new |

## 3. The nine cognitive stages

Not a strictly linear pipeline; feedback loops are explicit (§4).

| # | Stage | Owner | Inputs | Outputs | State read | State modified | Failure conditions | Evidence it worked |
|---|---|---|---|---|---|---|---|---|
| 1 | Perception | Coordinator | raw observation from env | interpreted `Observation` record in cognitive state | — | `current_observation` | malformed/unknown observation schema | observation logged with schema version |
| 2 | State construction | Coordinator, with ALS state | observation, retrieved memories, objective | updated situation model | ALS working state, WM, journal tail | cognitive state, ALS state (via contract) | contradictory state detected → self-regulation | state version increments, journal entry |
| 3 | Memory retrieval | Coordinator queries Icarus (associative) and persistence (episodic/learned) | cue derived from situation | retrieved associations + prior task outcomes | Icarus weights (read-only), persistent store | none (read-only) | retrieval confidence low / no match | retrieval record with provenance IDs |
| 4 | Reasoning / multi-step processing | **Coordinator** (explicit dependent-step processor over environment state; ALS intermediate-state maintenance supports it) | situation model, retrieved info | intermediate results, derived facts | WM | WM, journal | dependency unresolved | each dependent step's result traceable to its inputs |
| 5 | Planning | **Coordinator** (search over environment transition model) | objective, constraints, situation | ordered plan with preconditions/effects | env model, constraints | `current_plan` | no plan found within bound | plan artifact with steps |
| 6 | Action | Coordinator → environment; optional Icarus associative response as a learned reaction | selected action | env transition + observation | plan head | journal (attempt), env state | action rejected by env / no effect | journal attempt→outcome pair |
| 7 | Evaluation | Coordinator | expected vs observed outcome | success/failure per step; progress | journal, plan | `execution_results`, `progress` | mismatch, unexpected observation | evaluation entry with ground-truth comparison |
| 8 | Learning & adaptation | Icarus local plasticity on task-relevant associations; ALS across-episode adaptation; coordinator **verifies** learning occurred | outcome, cue–outcome pairs | updated Icarus weights (checkpointed); ALS state update | — | Icarus weights, ALS learning state | update applied but no behavioural change (must be detected, not assumed) | before/after probe: response change measured |
| 9 | Continuity | Coordinator + persistence | interruption event | checkpoint at defined boundary; resume | all of the above | persistent store | resume inconsistency | resumed run ≡ uninterrupted run (or logged deviation) |

## 4. Feedback loops (bounded)

| Loop | Trigger | Bound |
|---|---|---|
| Evaluation → planning | step outcome contradicts expectation | max N replans per episode (preregistered, default 3); then stop-and-report |
| Learning → memory | verified behavioural change | only via Icarus plasticity / ALS episode update; coordinator writes checkpoint after verification |
| Retrieval → reasoning | retrieved info changes situation model | retrieval results are tagged with provenance; low-confidence retrieval cannot delete state |
| Failure detection → state construction | contradictory state, failed action, repeated no-progress | after K consecutive failures (default 3) → stop and report failure, never silent retry loop |
| Uncertainty → information gathering | missing info identified at stage 2/4 | at most one information-seeking action per uncertainty; then proceed with explicit assumption recorded |

All loops write to the execution journal, so recursion is observable and bounded.

## 5. System boundaries

- The coordinator never inspects or modifies Icarus membrane/weight internals beyond the
  versioned API (`icarus_step`, snapshot/checkpoint, cue→retrieval, plasticity arm/disarm).
- The coordinator never modifies ALS parameters directly; ALS updates happen only through
  ALS's own learning, arbitrated as today (`OwnershipRegistry`/`UpdateArbiter`, register A6).
- ALS ↔ Icarus have **no direct channel in M1**; all exchange passes through the
  coordinator as `SharedSignal`s. Direct ALS→Icarus→ALS recurrence remains E4 research,
  not an M1 requirement.
- Environment state is authoritative for scoring; the system cannot pass by producing
  plausible text explanations.

## 5. Capability ownership matrix

Classifications use the WP1/WP2 audit categories (DEMONSTRATED / PARTIALLY DEMONSTRATED /
IMPLEMENTED BUT UNTESTED / ABSENT). "Use now" means usable through a demonstrated,
verified interface today.

| capability | primary owner | supporting | evidence classification | use now? | M1 acceptance requirement? |
|---|---|---|---|---|---|
| Active working memory | ALS | coordinator mirror | DEMONSTRATED (WP1) | yes (A1/A2/A4) | yes |
| Persistent associative memory | Icarus | persistence layer (snapshot ids) | DEMONSTRATED but bounded (WP2): cue→1-hop on structural edges, single readout MN9_L, retention tested ~30 trials, aliasing under interference untested | yes (I9) | yes (criterion A) |
| Episodic memory | **unassigned pending research** | coordinator journal (interim) | ABSENT (both audits) | interim only | no (journal covers continuity) |
| Semantic/factual knowledge | **unassigned pending research** | — | ABSENT (both) | no | no |
| State inspection and manipulation | ALS | coordinator probes | DEMONSTRATED (WP1) | yes (REQ-ALS-3 contract) | yes (evaluation) |
| Adaptive learning | Shared: ALS + Icarus | coordinator verifies (CTR-EVAL-1) | ALS DEMONSTRATED (supervised episodic; interference measured 0.735–1.000 with measured mitigations); Icarus DEMONSTRATED but bounded (P2 8/8 in a narrow characterized regime; reversal NEGATIVE; transfer weak, P1 4/6) | yes | yes (criterion D) |
| Selective forgetting | Icarus | ALS interference mitigation (partial) | DEMONSTRATED (graded erasure, WP2) | yes | supporting |
| Multi-step computation | **Hybrid coordinator** (explicit dependent-step processor) | ALS intermediate-state maintenance | coordinator: new, specified; ALS: DEMONSTRATED as computation-with-state (delay-30 family, WP1 §B17–18), reasoning ABSENT; Icarus: only one-step closed loop (E1 PASS 4/4), multi-step ABSENT | yes (to be built) | yes (criterion B) |
| Reasoning | **Hybrid coordinator** (bounded, task-specific) | — | ABSENT in both subsystems; not claimed as neural reasoning | yes (to be built) | criterion B covers dependent operations |
| Goal representation | Hybrid coordinator | ALS progress-field probe (delivered as a measurement, **causal criterion not met**: PC1 decodable 8/8, PC2 causally used 2/8 — phase is a correlate, not a cause) | coordinator: new, specified; ALS: ABSENT for causal use | yes (to be built) | yes (criterion C) |
| Planning | Hybrid coordinator | — | ABSENT in both | yes (to be built) | yes (criterion C) |
| Action selection | Hybrid coordinator | Icarus associative reactions as learned responses | coordinator: new; Icarus reward-driven selection ABSENT (WP2) | yes | yes |
| Environment interaction | Hybrid coordinator + env | — | new (specified) | yes | yes |
| Outcome evaluation | Hybrid coordinator | — | new (specified) | yes | yes |
| Uncertainty/failure detection | Hybrid coordinator | — | new (specified, bounded policy) | yes | yes (criterion E) |
| Task continuity | Shared: coordinator + persistence | ALS checkpoint now carries RNG states → deterministic resume **DELIVERED** (E1 PASS 4/4 bit-identical across a process boundary; E1b mid-episode PASS by episode restart); Icarus equivalence boundary **MEASURED**: trial/episode only (segmented stepping is not spike-equivalent) | mixed — boundary recovery specified | yes (action boundaries, OD-1) | yes (criterion E) |
| Checkpointing and recovery | Shared: coordinator checkpoint store | Icarus weight+config+learning-state checkpoint DEMONSTRATED (hash-verified, tamper-evident, cross-process) + API v1.1.0 `acquire/present_cue/erase`; full sim-state still ABSENT by design, segmented=continuous MEASURED NOT equivalent (REQ-ICA-4) | partial | yes at boundaries | yes (criterion E) |

## 6. What M1 deliberately does not include

General intelligence, NL fluency, open-ended self-modification, hardware control,
universal memory, arbitrary-domain generalisation (WP3 §13). Episodic memory beyond the
coordinator's journal + persistence store, and semantic knowledge, are marked
**unassigned pending research**, not silently assigned.
