# M1-STAGE3-V5.1 — Preregistration

**Protocol:** M1-STAGE3-V5.1 · **Status:** DRAFT — not frozen, not authorized · **Date:** 2026-11-16
**Machine-readable form:** `results/m1_stage3_v51/preregistration.json`
**Supersedes:** M1-STAGE3-V5 (the authorized V5 execution was an implementation failure; no hypothesis was tested)

---

## 1. Hypothesis

**H1 (necessity).** In the memory-dependent condition, trained ALS memory is necessary for successful task completion: removing the ALS (A2) or destroying the memory at retrieval (A3) causes a measurable impairment relative to the intact ALS condition (A1).

**H2 (causal use).** The system genuinely retrieves and uses the encoded information: the ALS read-back is consulted at the retrieval moment, its decoded value determines the coordinator's action, and the resulting action is verified against the environment's ground truth.

**H3 (substrate specificity).** Any contribution is attributable to the tested memory substrate rather than to information leakage or coordinator-only competence: A1 differs from the no-memory controls (A2, A7), and the Icarus-only comparator (A6) is distinguishable from it.

**The central requirement, unchanged:** ALS must provide information the coordinator genuinely needs, and removing that information must measurably impair task completion.

---

## 2. Why this preregistration exists in this form

V5 was authorized and executed against the frozen V5 package. It completed 56/56 units in 0.3 minutes with `md_complete = 0/56`. The diagnosis is unambiguous: **implementation failure; no hypothesis tested; M1 not qualified; SiR Level 1.**

V5.1 exists so the question can be asked properly. **The scientific design is unchanged.** Only the wiring is repaired. The corrections are documented in `docs/M1_STAGE3_V51_CHANGES.md`.

---

## 3. Scope

### 3.1 Arms (7) and units (56)

| # | Arm | ALS | Icarus | Perturbation |
|---|---|:--:|:--:|:--:|
| A1 | `e2e-md` | on | off | both |
| A2 | `e2e-md-als-off` | off | off | both |
| A3 | `e2e-md-als-blanked` | on, blanked at retrieval | off | both |
| A4 | `e2e-md-als-shuffled` | on, donor state | off | both |
| A5 | `e2e-md-no-perturbation` | on | off | none |
| A6 | `e2e-md-icarus-only` | off | on | both |
| A7 | `e2e-md-stateless` | off | off | both |

**n = 8 per arm · 56 experimental units total.**

### 3.2 Seed allocation (unchanged from V5)

Arm index *a* ∈ [0..6] uses environment seeds `210 + a*10 … 210 + a*10 + 7`. The ALS seed for arm *a*, seed *i* is `42 + a*100 + i`. The probe-seed base is `4500000`. Deterministic and seed-disjoint from V3, V4 and the calibration set.

**Calibration seeds** (900–907) are used **only** by the gates. They are disjoint from every experimental seed and are never used to select a metric after experimental outcomes exist.

**Disjointness from V5:** V5.1 reuses V5's allocation exactly. V5's execution used these seeds and produced an implementation failure — **no experimental seed has ever produced a scientific observation.** The reuse is legitimate because no outcome-dependent selection was made and the scientific design is unchanged. V5's evidence is preserved and never merged with V5.1's.

### 3.3 Frozen parameters

| Parameter | Value |
|---|---:|
| `readback_delay` | **6** |
| `r_sense` | **1** |
| `recovery_step_budget` | **40** |

The runner and the gate runner **must** receive all three explicitly and **must** refuse a missing or different value (`ParameterMismatch`). No silent fallback.

---

## 4. The read-back (frozen by G3, before any experimental seed)

| Field | Value |
|---|---|
| Candidate | **C5** |
| Configuration | **CFG-TRAINED** |
| Delay | **6** |
| Threshold | **0.0** |
| Held-out accuracy | **1.0** over 448 instances |
| Baseline | 0.071 |
| `decoder_sha256` | `852838583b7bf80957e1f1fa2a8c6cf1fa545d866df56930b2ae35fe614e91b5` |
| Checkpoint `sha256` | `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483` |

The candidate list, measurement definitions, minimum separation requirements, stability requirements and tie-break order were **frozen before calibration**. The selected quantity was fixed **before any experimental seed was accessed**. If no candidate qualifies, **G3 fails** — the metric is never chosen after seeing outcomes.

---

## 5. Endpoints

### 5.1 Primary — `md_complete`

Requires **all** of:

- `complete_after_perturbation`
- `memory_readback_used`
- `recovered_after_perturbation`
- `journal_chain_valid`
- `no_error_events`
- `repeated_completed_actions == 0`

**Derived from the recorded endpoints block only — NEVER from the unit status.** (Frozen finding F1.)

### 5.2 The causal chain

Every unit records the full chain, and each link is separately auditable:

```
discovery (perception) → encode (native cue) → perturbation (belief invalidated)
  → read-back (decoder) → action selection → verification against ground truth
```

### 5.3 Statistical analysis (unchanged)

- McNemar exact, paired by seed, two-sided α = 0.05; significance requires **b ≥ 6 of 8** concordant pairs.
- Clopper-Pearson 95% CI per arm, **no pooling**.
- The minimum attainable two-sided p at n = 8 is **0.0078125**.

### 5.4 Decision rules (unchanged from V5)

The rules are carried forward verbatim in `results/m1_stage3_v51/preregistration.json`. **No endpoint change, no sample-size change, no new arm.**

---

## 6. The seven mandatory gates

| Gate | Asserts | Status |
|---|---|---|
| G1 | no hidden coordinate is reachable from the cognitive system | PASS |
| G2 | the memoryless system fails within the recovery budget (0/8) | PASS |
| G3 | the ALS read-back distinguishes the relevant memory conditions | PASS |
| G4 | the post-perturbation state is solvable by at least one valid policy | PASS |
| G5 | the arms produce different trajectories | PASS |
| G6 | every arm persists every diagnostic field | PASS |
| **G7** | **the complete causal pathway works, through the production pathway** | PASS |

**A failed gate means no progression to the experiment** — no freeze, no review, no authorization, no execution.

**G7's status is not a scientific finding.** It establishes that the experiment *can test* the hypothesis.

### The ORACLE instrument

G4 and G5 use an ORACLE read-back answering with the true resource cell. It is a **gate instrument only** and is unreachable from an experimental arm: the runner refuses it outright, the coordinator requires an explicit opt-in that only the gate scripts set, and every episode records whether it was used.

---

## 7. Known limitations (acknowledged before execution)

- **n = 8 supports stronger evidence of the mechanism, not guaranteed power for every plausible effect size.** An effect in fewer than 6 of 8 seeds will not reach significance, so a null result remains consistent with a small effect.
- **A6 is interpreted narrowly.** An ALS-vs-Icarus difference does not establish that ALS is generally superior; a non-significant A1-vs-A6 contrast is **not** evidence of equivalence.
- **The ALS's delivered capability is bounded by its own contract.** The delivered trained checkpoint was trained on the ALS's own cue task. V5.1 does not assume the ALS can carry an arbitrary spatial code.
- **F1 (historical finding, retained).** Previous Hybrid runs used an **untrained** ALS checkpoint, because the frozen `load_real_als` never loads one. Their results are **not invalidated**, but they must **not** be interpreted as tests of trained ALS memory. The V5 execution is an instance of the same failure and is likewise **not** a scientific result.
- **G7 establishes that the experiment can test the hypothesis, not that the hypothesis is true.**
- **The ORACLE is isolated** by three independent guards.
- **The read-back is bound to one trained checkpoint and one cue codebook**, fitted on calibration seeds; the result does not generalise to other trained checkpoints.
- **M1 remains unqualified regardless of V5.1's outcome. SiR remains Level 1.**
- **No reinterpretation of V4**: its scientific and governance conclusions stand as recorded.

---

## 8. Claims V5.1 cannot establish

- general reasoning
- persistent memory beyond the coordinator journal
- replicated acquisition beyond the single characterised configuration
- SiR Level 2
- that ALS is generally superior to other memory substrates

---

## 9. The authorization boundary

**This package is a DRAFT.** It carries `execution_authorized: false`.

Authorized and complete: D1–D3 implementation, G7 implementation, the G1–G7 re-execution on calibration data, the consolidated implementation/package review, and the preparation of the V5.1 frozen package.

**Not authorized and not done:** freezing V5.1, creating the V5.1 execution authorization record, accessing experimental seeds, running the 56 experimental units.

**The frozen manifest and this preregistration must retain `execution_authorized: false`.** The external record alone carries execution authority — and it does not yet exist.
