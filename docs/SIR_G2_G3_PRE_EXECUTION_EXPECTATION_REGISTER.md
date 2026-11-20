# ICA-G2/G3 — Pre-Execution Expectation Register

**Status:** **RECORDED BEFORE ANY EXPERIMENTAL EXECUTION.** This document fixes the scientific expectations that must be in place *before* a G2/G3 run is authorized, so that a negative result cannot be misread as a defect, a surprise, or a post-hoc rationalisation.

**Date:** 2026-11-16
**Decision origin:** owner's instruction, 2026-11-16 — *"Correctly calculated leg-2 accessibility is not currently expected to be a reliable learnability predictor... Preserve the original predictor definitions, thresholds, candidate set and decision criteria. Do not weaken or replace them to obtain a successful prediction. If P-1 through P-4 fail after correction, report that honestly. `NOT-PREDICTIVE (BOUNDED)` must remain a legitimate scientific outcome."*

**No experiment has been run. No experimental seed has been accessed or allocated.**

---

## 1. Why this register exists

Two of the three blockers the consolidated review found were in the *instrument*, not the science — and one of them (F-1) was a **directional error** that would have made the structural screen admit every candidate. The corrected calculation has now been validated against the Phase 2 screen, and **the corrected numbers change what the evidence already says.**

The risk this register mitigates: with the predictor now measuring the right thing, a negative result could be misread as an implementation problem rather than as a finding. **It is not an implementation problem.** The expectation is recorded here so the negative is interpreted correctly.

---

## 2. The corrected leg-2 values, and what they already show

**Validated against `scripts/phase2_pool_prefilter.py` on the same frozen snapshot** — all three predictor fields (`max_leg2`, `n_strong_routes`, `coincident_leg1_on_maxleg2`) agree for every candidate:

| Candidate | Location | Phase 2 `max_leg2` | Corrected G3 `leg2_max` | Strong route? | **Measured acquisition outcome** |
|---|---|---:|---:|:---:|---|
| GNG521 `[15957,16327]` | L_A | 96 | **96** | yes | **acquired** — 84.0 Hz |
| GNG557 `[12595,12901]` | L_C group | 92 | **92** | yes | **FAILED** — 8/9 Hz |
| GNG557 `[12595]` | L_C single | 92 | **92** | yes | **FAILED** — 8/9 Hz |
| GNG491 `[14094]` | L_B | 0 | **0** | no | **acquired** — 72/77, 72/67 Hz |
| GNG610 `[128102]` | L_D | 0 | **0** | no | FAILED — 33/22, 14/25 Hz |

**The corrected leg-2 does not separate the outcomes.** L_B acquires with **no** strong leg-2 route; L_C has one (92) and fails. This is consistent with `phase2_pool_prefilter.py`'s own record: GNG557 *"learn YES (20 Hz @1e-4)"* — **20 Hz is below the 41.5 Hz retrieval threshold**, so even the Phase-2 screen's positive result for GNG557 was sub-threshold.

---

## 3. Recorded expectations

| ID | Expectation | Basis | Confidence |
|---|---|---|---|
| **E-1** | **P-1 (`leg2_max`) is NOT expected to be a reliable learnability predictor.** The DEV classes overlap in the wrong direction: an acquired cue (L_B) has leg2 = 0 while a failed cue (L_C) has leg2 = 92 | the corrected values above, §2 | **High** — computed, not speculated |
| **E-2** | **P-2 (`coincident_leg1`) is NOT expected to separate the outcomes either.** GNG557 has coincident_leg1 = 30 (the highest of the four) and FAILED; GNG521 has 3.0 and acquired; GNG491 and GNG610 have 0 | Phase 2 + corrected G3, same snapshot | **High** |
| **E-3** | **P-6 (`in_degree`) is NOT expected to separate the outcomes.** L_B (GNG491) has the **highest** in_degree (101) and acquired; L_C (GNG557) has 19 and failed | the corrected in-degree values (§5) | **Moderate** — computed, but n=4 DEV cues |
| **E-4** | **The structural screen, as specified, would exclude the cue that SUCCEEDED (L_B) and admit the cue that FAILED (L_C).** This is a measured property of the candidate set, not a defect in the screen | the corrected values above | **High** |
| **E-5** | **P-9 (`spike_response_rate`) is expected to fail**, and is retained as the designated expected-fail control | L_D engages MOST (415–547 spikes) and FAILED; L_B engages LEAST of the three P1 cues (263–295) and SUCCEEDED | **High** — engagement magnitude is already falsified |
| **E-6** | **The most likely G3 verdict is `NOT-PREDICTIVE (BOUNDED)`.** The alternative is `BOUNDED-BY-SCREEN`, if the screen's exclusion rate on VAL exceeds DEV's by more than the preregistered margin | E-1 … E-5 | **Moderate** |

### What E-4 means for the owner's constraint

The owner required that **a failed predictor must not become an informal justification for excluding difficult cues.** E-4 is the concrete form of that risk: the specified screen, applied to the measured values, **excludes the cue that acquired and admits the cue that failed.**

**Therefore the screen must not be used to select candidates for the G2 acquisition matrix.** Its only legitimate role is the one the specification gives it — a *selection-stage* screen applied identically to DEV and VAL, with every exclusion published as `EXCLUDED-BY-SCREEN`, and **never** as `FAILED`. **The G2 acquisition matrix is defined by the eight preregistered mandatory cells, not by the screen.** This is already the design; E-4 confirms it must stay that way.

---

## 4. What would count as a positive result

**Stated in advance, so it cannot be redefined afterwards:**

A `PREDICTIVE` verdict would require a candidate that, with its DEV-fitted threshold transferred unchanged, correctly classifies ≥ 3 of 4 VAL cues **with both outcome classes present**, **admits no cue that then fails** (V2), and **does so without the screen having excluded the hard cases** (V5).

**None of P-1, P-2, P-6 or P-9 is expected to meet that bar on the existing evidence.** If one does, that is a genuine and interesting finding — and it would need the mechanism arms (ablation / route lesion) to become a causal claim, which the G3 protocol does not include.

---

## 5. What would count as a negative result

**`NOT-PREDICTIVE (BOUNDED)` is a legitimate, publishable, Level 2-relevant outcome.** On that verdict the protocol must report:

1. every candidate's held-out performance, individually, **including the ones that failed** — a failed candidate is a result, not an absence;
2. the **limits of predictability characterised** — which candidate classes fail to separate the outcome classes at all, versus separate but transfer poorly; whether the failures are systematic or idiosyncratic;
3. the **minimum additional information** that would be required to predict better, with its cost;
4. an explicit statement that **no cue is excluded on predictor grounds**, and that ICA-G2's regime findings stand on their own.

### The scientific value of that negative

> **Icarus may prove capable of associative learning under certain conditions without its structural properties being sufficient to predict which associations will succeed.**

If `NOT-PREDICTIVE (BOUNDED)` is the verdict, the finding is: **the substrate's learned associations cannot be selected in advance by the structural properties available in the frozen snapshot.** That is a *design constraint on SiR's architecture*, not a defect in Icarus. It would mean any future integration must **measure** acquisition rather than **screen** for it — which constrains every protocol that follows, and is exactly the kind of architectural knowledge Level 2 requires before the unified system is designed around the substrate.

**This is the owner's stated possibility, recorded before the run so that it can be reported rather than reasoned into.**

---

## 6. What must NOT change

**Explicitly frozen, per the owner's instruction:**

- the predictor definitions (P-1 … P-10), including P-9 as the expected-fail control;
- the thresholds (V1 ≥ 3 of 4; V2 zero admitted failures; V5 margin 0.25; `VAL_MIN_EXPECTED_FAIL/SUCCEED` = 2/2);
- the candidate set — **P-6 is implemented, not withdrawn**;
- the decision criteria (V1–V5, the five verdict classes, the fail-closed ordering including Amendment A1);
- the G2 design (eight mandatory cells, five controls, six evidence items, A1–A6, the reproduction gate).

**No predictor may be weakened, replaced, or re-thresholded in order to obtain a successful prediction.** If a predictor fails, it fails, and it is reported.

---

## 7. The standing hypotheses and the pre-registered null order

**Unchanged** — recorded here so the expectations above cannot be mistaken for a change of hypothesis:

| Hypothesis | Statement | Status against existing evidence |
|---|---|---|
| **H2-1** | Acquisition depends on the cue population, not the location concept | untested by G2 |
| **H2-2** | Candidate definition is load-bearing (single vs group) | untested; note L_C single and L_C group both have leg2 = 92 |
| **H2-3** | Dose is sufficient for at least one currently-failing candidate | untested — **a hypothesis, not a design premise** |
| **H2-4** | Acquisition predicts reliable cue-alone retrieval above 41.5 Hz | supported by the existing evidence at n=1 and n=2 |
| **H2-5** | Acquisition reliability is bounded and measurable | untested |
| **H2-6** | Stimulus configuration matters independently of dose | untested |

**The pre-registered interpretation order for any null** is unchanged and must be recorded as checked, in order: (1) guard or threshold artefact → (2) candidate-definition artefact → (3) leg-2 route absence → (4) plasticity mechanism insufficient. **The fourth may not be concluded without recording that the first three were checked and what each returned.**

**Note the interaction with E-1/E-2:** if a cue fails at every dose, interpretation step (3) "leg-2 route absence" will often **not** apply — because the failing cues have *strong* leg-2 routes and the succeeding one has none. **The diagnosis will have to be "the leg-2 route is present but insufficient", which is a different statement and points at the plasticity mechanism (step 4) rather than at the anatomy.** That is a substantive, checkable prediction and it is recorded here in advance.

---

## 8. Integrity of this register

| Property | Status |
|---|---|
| Recorded before any experimental execution | **YES** — no experiment has been run; no experimental seed accessed or allocated |
| Derived from computed values, not speculation | **YES** — every expectation cites the corrected calculation on the frozen snapshot |
| Changes any predictor, threshold, candidate or criterion | **NO** — §6 freezes all of them |
| Prevents a negative from being read as a defect | **YES** — §3 E-1…E-6, §4, §5 |
| Preserves the owner's constraint on exclusion | **YES** — §3 E-4 |
| Modifies any closed V5.1 evidence | **NO** |

**This document authorizes nothing.** It is an expectation register, to be read alongside the frozen package at the moment an execution decision is made.
