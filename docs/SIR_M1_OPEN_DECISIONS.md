# SIR M1 — Open Decisions (WP3)

Unresolved architectural/scientific decisions. None are silently assumed elsewhere in
the spec; each has options, trade-offs, evidence required, and a recommended next decision.

| ID | decision | options | trade-offs | evidence required | recommendation |
|---|---|---|---|---|---|
| OD-1 | Recovery granularity | (a) task/action-boundary checkpoints only; (b) full mid-simulation neural recovery | (a) simpler; matches Icarus's hash-verified weight/trial-level checkpointing and ALS's episode-boundary resume (12/12 @1e-6); (b) only if M1 must resume mid-step — WP2: full sim state ABSENT by design (`simulate_lif` stateless per call), segmented=continuous **UNTESTED** | REQ-ICA-4 equivalence test; REQ-ALS-2 checkpoint completeness | **(a) for M1**; revisit after REQ-ICA-4/REQ-ICA-7 evidence |
| OD-2 | ALS input route for Icarus signals in M1 phase 1 | (a) interim reserved node-feature column (register A3 BYPASSED, E0-proven); (b) wait for REQ-ALS-1 documented activity port | (a) works today, keeps ALS unmodified; (b) cleaner semantics, blocks on ALS agent | REQ-ALS-1 delivery | **(a) for M1 phase 1**; REQ-ALS-1 for phase 2 / E1 / E3 |
| OD-3 | Direct ALS↔Icarus channel | (a) coordinator-mediated only; (b) direct bidirectional (E4 route) | (a) clean ownership, no shared-semantics assumption; (b) richer recurrence, unproven benefit | E4 results | **(a) for M1**; decide after E4 |
| OD-4 | Coordinator reasoning implementation | (a) explicit dependent-step processor over env state; (b) learned (ALS/Icarus) reasoning | (a) deterministic, verifiable, no unearned capability claims; (b) more general but neither subsystem demonstrates multi-step reasoning (WP1/WP2) | M1 criterion B results under (a) | **(a) for M1**; (b) is research, not M1 |
| OD-5 | Episodic memory owner | unassigned (ALS: ABSENT cross-execution; Icarus: not demonstrated as episodic) | coordinator journal + persistence is the interim mechanism | a WP1/WP2 follow-up audit or new experiment | keep **unassigned pending research**; interim = coordinator journal |
| OD-6 | Semantic/factual knowledge | unassigned (ABSENT in both) | M1 task uses only structured objectives, no world knowledge needed | — | keep unassigned; out of M1 scope |
| OD-7 | Dependence on gradient-based learning (B3) | (a) M1 learning criterion served only by demonstrated mechanisms (Icarus local plasticity, ALS episode adaptation); (b) include B3 Arm B | B3 Arm B is **unqualified** (all six bounded configurations + all six batched configurations sit at the 0.550 majority baseline) | B3 qualification (batched → class-balanced → longer budget, in order) | **(a)** — the loop must verify learning occurred and never depend on unqualified B3 |
| OD-8 | Acceptance thresholds | values fixed in SIR_M1_ACCEPTANCE_CRITERIA.md before any run | deterministic env makes per-seed outcomes deterministic; thresholds are seed-count based | review approval of the acceptance doc | confirm at architectural review; do not change post-hoc |
| OD-9 | Icarus population-rate vs per-neuron drive | (a) population rates only (current adapter); (b) REQ-ICA-2 per-neuron drive | (a) proven in integration; (b) finer control, unproven benefit | REQ-ICA-2 delivery + E2 | **(a) for M1**; (b) with E2 |
| OD-10 | Icarus learnability regime for criteria A/D | (a) run only inside the characterized acquisition regime (GNG521-class, P2 8/8); (b) attempt broader regimes in M1 | the held-out accessibility predictor failed (P1 NEGATIVE-ACQUISITION, 4/6) — learnability is measured but not yet predictable; reversal is NEGATIVE, so no reversal may be required | REQ-ICA-8 regime characterization (WP2 §E.5) | **(a) for M1**; M1 tasks use only cue→1-hop acquisition in the characterized regime |

**Most important unresolved scientific question:** whether the coordinator's explicit
planning over environment state plus Icarus's demonstrated associative memory is
*sufficient* for the five M1 criteria without any new neural learning mechanism — i.e.,
whether M1 can pass with learning restricted to mechanisms WP1/WP2 actually demonstrated.
