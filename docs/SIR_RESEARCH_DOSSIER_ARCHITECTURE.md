# SiR Research Dossier — Architecture (WP3 dossier, read-only)

**Status:** documentation only. No capability is claimed beyond what the cited artefacts
establish. The Stage 3 v2 execution is **active**; this dossier does not inspect its live outputs
and does not infer or report its outcome. No AGI / frontier-intelligence / transformer-superiority
claim is made anywhere in this dossier.

## 1. Research vision and motivation

**What SiR is.** An experimental research programme investigating an alternative to
transformer-centric construction of an intelligent computational system: a **unified cognitive
architecture** assembled from specialized computational substrates coordinated by an explicit,
auditable cognitive loop. Long-term objective: learning, memory, reasoning, perception, state
construction, goal management, planning, action selection, evaluation, self-regulation, and
continuity across tasks and sessions.

**The problem it investigates.** Whether a *modular* system — a coordinator that owns goals,
planning, evaluation and continuity, plus specialized learning/memory substrates behind versioned
interfaces — can demonstrate integrated cognitive capabilities in a controlled, machine-verifiable
task, with every claim traceable to a preregistered experiment. This is a **research hypothesis**,
not an established result: the established results so far are bounded component and loop-level
evidence (see `SIR_RESEARCH_DOSSIER_HYBRID_EVIDENCE_REGISTER.md`).

**Why combine specialized substrates instead of relying on a conventional transformer.** The
hypothesis is that some capabilities are better carried by dedicated mechanisms with their own
evidence: a spiking, connectome-derived neural substrate for associative learning and forgetting
(Icarus), a GNN+SSM hybrid for relational computation and temporal state (ALS), and an explicit
coordinator for the functions neither subsystem has demonstrated (goals, planning, evaluation,
journal, continuity). Whether this composition yields any *demonstrated performance advantage* over
a conventional architecture is **unproven** — no comparative evidence exists and none is claimed.

**Scientific hypotheses underpinning the approach** (each currently hypothesis, not result):
1. A coordinator-centric loop with explicit state ownership can integrate heterogeneous substrates
   behind versioned contracts. *(Partially supported: integration demonstrated with explicit
   limitations — Stage 2 verdict B, commit `1c526b8`.)*
2. A connectome-derived spiking substrate can acquire, retain and erase task-relevant associations
   in a narrow characterized regime. *(Component-level demonstrated at n=1, probe commit `7d4541b`;
   task-level use in the loop is what Stage 3 tests.)*
3. Specialized learning substrates can contribute measurably inside one cognitive loop.
   *(Not yet demonstrated on real substrates; the v1 real-substrate matrix failed qualification —
   historical evidence, commit `e907a95`.)*

## 2. System architecture — three codebases

| Codebase | Responsibility | Own description (repo README) |
|---|---|---|
| **Artificial Learning System** (`Artificial Learning System/artificial_cns`, unmodified) | Adaptive learning and internal computational state: hybrid **GNN + SSM** over a stable `GraphData` interface | "hybrid neural architecture — GNN for structured relational computation + SSM for temporal state and memory" |
| **Project Icarus** (`fly-cognition`, unmodified, pinned `8a757c7`) | **Connectome-derived spiking neural substrate**: Drosophila MaleCNS (male-cns:v0.9 via neuPrint), 40,290-neuron / 336,245-synapse closure, LIF dynamics, signed weights; associative acquire/retain/erase with a frozen 150,000-spike/trial stability guard | "Learning, keeping, and unlearning in a connectome-derived neural substrate" |
| **Hybrid Integration Prototype** (`SIR program`) | Cognitive-loop coordination and experimental integration; owns goals/planning/evaluation/journal/continuity; never overwrites ALS or Icarus | coordinator-centric M1 loop (below) |

### High-level architecture

```mermaid
flowchart LR
  subgraph ENV["M1 environment (coordinator-owned, deterministic)"]
    E[GridFetchEnv<br/>ground truth + state_hash<br/>obstacle / perturbation hooks]
  end
  subgraph HY["Hybrid Integration Prototype (coordinator)"]
    C[Coordinator: 9-stage cognitive loop<br/>bounded replans/failures, stop-and-report]
    PL[Planner: explicit dependent-step processor]
    ST[cognitive_state.v1<br/>owner-labelled subsystem state]
    J[ExecutionJournal: append-only, hash-chained]
    PS[Persistence: atomic content-hashed checkpoints]
    SC[Experiment harness: preregistered matrix,<br/>lock + authorization + attempt ledger]
  end
  subgraph ALS["Artificial Learning System (unmodified)"]
    A[RealALSWorkingMemory<br/>GraphTemporalModel step / inspect<br/>live snapshot + checkpoint inspection]
  end
  subgraph ICA["Project Icarus (unmodified @8a757c7)"]
    I[RealIcarusAssociativeMemory<br/>fly/api.py v1.1.0:<br/>acquire / present_cue / erase<br/>guard 150k spikes/trial ABSOLUTE]
  end
  E <-->|observe / act| C
  C --> PL
  C <--> ST
  C --> J
  C <--> PS
  C <-->|WorkingMemoryPort| A
  C <-->|AssociativeMemoryPort<br/>allowlist: acquire_location,<br/>retrieve_location, present_cue (read-only), probe, blank_trials| I
  SC -->|runs / scores| C
  SC --- J
```

**Information flow / state ownership.** The environment is the authoritative scorer (the
coordinator only sees `observe()`; ground truth is never exposed). The coordinator owns cognitive
state, plans, the execution journal and continuity. ALS owns its working-memory state
(`authoritative_for_progress=False` — the registered ALS progress probe is a correlate, decodable
8/8 but causally used 2/8). Icarus owns its learned weights and associations. ALS↔Icarus have **no
direct channel**; all exchange passes through the coordinator. Memory and learning
responsibilities: Icarus = persistent associative memory (bounded regime); ALS = working state /
across-episode adaptation; coordinator journal + persistence = interim episodic continuity.
Error handling and safety boundaries: bounded feedback loops (max 3 replans / 3 consecutive
failures then stop-and-report), learning is verified by probe before being claimed, the runner
enforces an exclusive namespace lock, hash-pinned external authorization, an append-only
fail-closed attempt ledger, per-unit exception containment, and the substrate guard is absolute.

## 3. The unified cognitive loop (intended design vs implemented)

Nine stages (`docs/SIR_M1_ARCHITECTURE.md` §3, implemented in `src/m1/coordinator.py`):

1. **Perception** → 2. **State construction** (with ALS state) → 3. **Memory retrieval** (Icarus
   associative, read-only; persistence) → 4. **Reasoning / multi-step processing** (coordinator's
   explicit dependent-step processor — OD-4a) → 5. **Planning** (coordinator search over the
   *known* grid) → 6. **Action** (env transition) → 7. **Evaluation** (ground-truth comparison) →
   8. **Learning & adaptation** (Icarus plasticity / ALS episode update; coordinator verifies by
   probe) → 9. **Continuity** (checkpoint at an action boundary; resume in a new process).

Feedback loops are explicit and bounded: evaluation→planning (≤3 replans), learning→memory (only
after verified change), failure detection→state construction (≤3 consecutive failures →
stop-and-report), and every loop writes to the hash-chained journal.

**Implemented vs conceptual:** stages 1–9 are implemented and tested at loop level on the
*reference* ports (reference matrix A–E all PASS, `prototypes/results/m1_experiment.json`); the
real ALS and real Icarus ports are implemented and component-tested, and Stage 2 integrated them
with explicit limitations (verdict B). The full loop on **real substrates** is exactly what the
frozen Stage 3 v2 experiment is designed to test; its execution is active and its outcome is not
reported here.

## 4. Research differentiation (conceptual, not demonstrated advantage)

Conceptual differences from a transformer-centric stack: connectome-derived spiking computation
with measured plasticity/forgetting; a GNN+SSM learning substrate with ablation-style controls;
explicit state ownership and an auditable journal; separation of learning vs orchestration
responsibilities; a bounded modular loop rather than a single monolithic model. **These are
architectural differences only.** No comparative performance advantage over transformers is
claimed; no such comparison has been run.
