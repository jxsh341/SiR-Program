# ICA-G2/G3 — Gap Traceability

**Status:** **DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION.**
**Purpose:** map G2/G3 outcomes to ICA-G1–G8 and to the existing Level 2 requirements.
**Date:** 2026-11-16

**Governing principle (owner, 2026-11-16):** *every capability developed from this point must have a traceable contribution to the Level 2 evidentiary requirements.* This document is that traceability for Workstream 1's two gaps.

---

## 1. The Level 2 bar being traced to

From `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5 — the **pre-existing** bar, not a new one:

> *"Evidence needed before declaring Level 2: new preregistered experiments demonstrating those capabilities on real substrates, each independently reviewed and separately authorized, plus the audit checklist green on each package. Until then: no Level 2 claim, no AGI/frontier-intelligence claim, and M1 acceptance ≠ Level 2."*

| Bar item (Branch 5) | G2/G3 relevance |
|---|---|
| General reasoning | **None.** Not addressed; Icarus does not contribute (no compositional/multi-hop battery) |
| General / episodic memory — persistent memory beyond the coordinator journal | **Indirect only.** G2's retention probes touch within-episode retention, not cross-execution persistence (ICA-G7) |
| **Replicated acquisition beyond the single characterised configuration** | **DIRECT — primary target of G2 and G3** |
| **Real-substrate A–E outside the bounded claim regimes** | **DIRECT — G2's regime definition is what "outside the bounded regimes" must be measured against** |
| **Any integrated-system claim beyond the seeded GridFetch/GNG521 regime** | **Indirect.** G2/G3 are substrate-only; they are a **prerequisite** for ICA-G8, not a contribution to it |

---

## 2. G2/G3 → ICA-G1–G8

| Gap | Description | Closed by | **Partially addressed** | **Not addressed** | Evidence needed for closure |
|---|---|---|---|---|---|
| **ICA-G1** | Only one location cue (L_A) has a demonstrated acquire→retrieve association, at n=1 | **G2** | **G3** (predictability of the regime) | — | G2 cell verdicts at confirmatory n with all six evidence items; G3's predictor if PREDICTIVE |
| **ICA-G2** | Two of four proposed location cues (L_C, L_D) fail acquisition at 20 trials | **G2** | **G3** | — | G2's dose/definition/drive factors; the §0.3 candidate-definition test; the preregistered interpretation-order checks |
| **ICA-G3** | No predictive criterion for which cue populations can acquire (P1 predictor failed 4/6) | **G3** | **G2** (supplies the DEV outcomes G3 needs) | — | G3's per-candidate held-out results, including the failed candidates; the null/anti-predictor controls |
| **ICA-G4** | Single readout channel — location identity is supplied by coordinator metadata | — | **G2** (documents the constraint per cell) | **NOT ADDRESSED** | Population-coded readout demonstrated, or the Level 2 claim scoped so it does not depend on one. **Structural substrate change — out of scope for G2/G3** |
| **ICA-G5** | Coverage below task scale — 7 distinct task cells; only 3/8 inside the cue set; 0 with a demonstrated association | — | **G2** (establishes how many cues can acquire) | **NOT ADDRESSED** | G2's regime result, **plus** ICA-G4's identity resolution, **plus** a task-scale coverage argument. **Strictly downstream of G1, G2 and G4** |
| **ICA-G6** | Selective modification only at n=4, single cue set, hash-level retention | — | **G2** (retention probes at confirmatory n) | **NOT ADDRESSED** | A second cue set, behavioural (not hash-only) retrieval evidence, selective modification under multi-association load. **Requires G2's regime first** |
| **ICA-G7** | Cross-execution persistence absent | — | — | **NOT ADDRESSED — and correctly so** | An explicit architectural ruling (substrate vs coordinator). **A Hybrid-architecture decision, recommended for Workstream 2** |
| **ICA-G8** | No real-Icarus contribution to any task-level decision has ever been demonstrated | — | — | **NOT ADDRESSED** | A real-Icarus task-level arm — **strictly downstream of G1, G2, G4, G5.** Designing it before those close would repeat the V5/V5.1 mistake at the level of experimental design |

---

## 3. Outcome → gap-closure mapping

**How each possible G2/G3 outcome maps to what it closes.** This is the mechanism that makes the workstream's progress auditable rather than rhetorical.

### 3.1 G2 outcomes

| G2 result | Closes | Does not close | Traceable Level 2 contribution |
|---|---|---|---|
| **All four cues ACQUIRED-RELIABLE** at a preregistered condition | **ICA-G1** (confirmatory, not n=1), **ICA-G2** | **ICA-G3** (still needs G3), ICA-G4, ICA-G5, ICA-G6, ICA-G7, ICA-G8 | *replicated acquisition beyond the single characterised configuration* — a **characterised** regime, not a single cue |
| **L_C and L_D fail at every dose; L_A and L_B acquire reliably** | **ICA-G1** (confirmatory for the regime that exists), **ICA-G2** (the boundary is now characterised) | as above | *replicated acquisition* — and a **bounded** characterisation of where the capability ends. **A bounded, measured acquisition regime is itself Level 2-relevant** |
| **L_C acquires only under the group definition** | **ICA-G2** (the §0.3 mismatch is confirmed as causal), **ICA-G1** | as above | as above, plus a **candidate-definition requirement** for any future cue selection |
| **L_C/L_D acquire at higher dose** | **ICA-G2** (dose sufficiency), **ICA-G1** | as above | as above, with a **dose requirement** carried into any future protocol |
| **Mixed results across reps** | **ICA-G1** partially — reliability characterised as variable | as above | as above, plus the **H2-5** finding that acquisition reliability is cue-dependent. **MIXED is reported per rep, never as PASS** |
| **Reproduction gate fails** (an incumbent cell does not reproduce) | **Nothing.** The protocol stops | everything | **A non-reproduction is itself the finding** and must be investigated before any other cell is interpreted |

### 3.2 G3 outcomes

| G3 result | Closes | Does not close | Traceable Level 2 contribution |
|---|---|---|---|
| **PREDICTIVE** (a candidate meets V1–V5 on held-out cues) | **ICA-G3** | ICA-G4, G5, G6, G7, G8 | *replicated acquisition* — a **characterised and predictable** regime. **The strongest possible contribution from this workstream** |
| **NOT-PREDICTIVE (BOUNDED)** | **ICA-G3 as a bounded negative** — the limits of predictability are now *known* rather than *assumed* | as above | as above, with the boundary stated. **A bounded negative about predictability is a Level 2-relevant result**: it establishes that acquisition must be *measured*, not *screened* — which then constrains every future protocol |
| **PREDICTIVE-INCONCLUSIVE** (no outcome class represented in VAL) | **Nothing.** The protocol reports the design failure | everything | **A fail-closed verdict.** The protocol has not tested discrimination and must not claim to have |
| **CRITERION-TOO-WEAK** (the null predictor satisfies V1) | **Nothing.** The criterion must be tightened and re-registered | everything | as above — **a criterion that a trivial rule satisfies has measured nothing** |
| **BOUNDED-BY-SCREEN** (the exclusion rate rose on VAL) | **Nothing.** The predictor is not usable for exclusion | everything | as above — **a predictor that works only because hard cases were filtered out is not predictive** |

---

## 4. The dependency chain — why G2/G3 must come before ICA-G8

```
ICA-G2 (acquisition regime)  ──┐
                               ├──▶ ICA-G1 (confirmatory acquisition) ──┐
ICA-G3 (predictability)  ──────┘                                     │
                                                                     ├──▶ ICA-G5 (task-scale coverage) ──▶ ICA-G8 (real-Icarus contribution)
ICA-G4 (identity / readout) ─────────────────────────────────────────┘
```

**ICA-G8 — the real-Icarus task-level arm — is the last link, not the next one.** Designing it before G1, G2 and G4 close would put a real substrate into a task it has not been shown capable of serving, whose failure would be uninterpretable: a failure of the substrate, of the task's demands, or of the wiring — indistinguishable. **That is the V5/V5.1 failure mode reproduced at the level of experimental design**, and it is the reason the owner's dependency order is capability → design → integration.

**And the cost of getting it wrong is specific:** a failed ICA-G8 arm would consume a freeze, an authorization and an execution cycle, and would leave the record carrying an ambiguous null — the exact shape of the V5 result, which cost a protocol generation to diagnose.

---

## 5. What G2/G3 do NOT contribute to — the counter-traceability

**Recorded so neither this workstream nor any later one claims credit for these.**

| Capability | G2/G3 contribution | Why not |
|---|---|---|
| General reasoning | **None** | No compositional/multi-hop battery; one-step closed loop only |
| Autonomous planning / goal management | **None** | Coordinator-owned by design; no planner/goals/reward-driven selection in the substrate |
| The unified cognitive loop | **None** | An integration property, not a substrate property. **This workstream cannot deliver it and must not be asked to** |
| General episodic memory | **None** | Cross-execution persistence absent (ICA-G7) |
| Robust reversal learning | **None** | Measured negative; potentiative-only weights |
| Trust arbitration | **None** | Workstream 2; and per the dependency order it needs a substrate with a characterised regime to arbitrate over |
| M1 qualification | **None** | M1 is a separate milestone; **M1 acceptance ≠ Level 2** |
| Real-Icarus task contribution | **None directly** | ICA-G8 is downstream; G2/G3 are its prerequisites |

---

## 6. Traceability to the standing safeguards

Every G2/G3 design choice traces to a standing rule, so the workstream inherits the safeguards rather than re-deriving them:

| Standing rule | Where it appears in G2/G3 |
|---|---|
| **Uncertainty before trust** | G2/G3 record `confidence` and `readout_hz` but **neither enters any decision path** — the substrate's confidence is measured and ignored, exactly as the current architecture does |
| **Evidence before claims** | The six-item requirement, per rep, with item 5 (evidence the state reached the consumer) as the item that closes the A4/A6 blind spot |
| **Capability before integration** | G2/G3 are **substrate-only**; the integration arm (ICA-G8) is explicitly last |
| **MIXED is a verdict, not a partial PASS** | Cell-verdict rules and the G3 verdict table |
| **Trajectories, not endpoints** | The `acq_curve` endpoint; the full cue-alone trajectory across dose |
| **Preserve negatives in place** | The incumbent failures (L_C, L_D) are **reproduction checks**, not excluded cases |
| **Preregister interpretation order for nulls** | G2 §2.6 — four-step check order; the fourth cannot be concluded without recording the first three |
| **Raw artefacts retained** | Evidence requirements §8 — with the gitignore-whitelist pattern, because the n=8 precedent shows what is lost otherwise |
| **A failed predictor must not become an exclusion criterion** | G3 §6 — four mechanisms, including V2's asymmetry and the mandatory `NOT-PREDICTIVE (BOUNDED)` outcome |

---

## 7. Summary map

| Deliverable | Gap | Level 2 bar item | Status |
|---|---|---|---|
| `SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md` | ICA-G2 (+ G1) | replicated acquisition; outside the bounded regimes | **Design complete** |
| `SIR_G2_G3_G3_PROTOCOL_SPECIFICATION.md` | ICA-G3 (+ G1) | replicated acquisition — characterised and predictable | **Design complete** |
| `SIR_G2_G3_EVIDENCE_REQUIREMENTS.md` | all | the six-item requirement, enforced per rep | **Design complete** |
| `SIR_G2_G3_STATISTICAL_ANALYSIS_PLAN.md` | all | fail-closed verdict logic; no selective reporting | **Design complete** |
| `SIR_G2_G3_GAP_TRACEABILITY.md` | all | this document | **Design complete** |
| `SIR_G2_G3_LIMITATIONS_REGISTER.md` | all | what even success does not establish | **Design complete** |

**Design complete ≠ authorized.** The next decision is whether to authorize protocol implementation (writing the frozen harness and analysis script) — which is itself a separate decision from execution.
