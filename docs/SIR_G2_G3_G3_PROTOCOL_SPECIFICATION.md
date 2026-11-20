# ICA-G3 — Learnability Prediction Protocol Specification

**Status:** **DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION.** No code written, no seeds drawn or accessed, no run performed, no freeze.
**Workstream:** 1 of 4 (Icarus capability → trust arbitration → unified integration → Level 2 validation)
**Gap addressed:** ICA-G3 (evidence from `docs/SIR_WORKSTREAM1_ICARUS_CAPABILITY_REQUIREMENTS.md` §4)
**Level 2 bar item:** *replicated acquisition beyond the single characterised configuration* — a Level 2-relevant claim needs the acquisition regime to be **characterised**, not merely observed.
**Date:** 2026-11-16
**Decision origin:** owner's authorization of protocol design only, 2026-11-16.

---

## 0. The problem this protocol exists to solve

**The previous predictor never tested learnability.** `scripts/phase7b_analysis.py` docstring, verbatim:

> *"does footprint accessibility predict **unlearnability** on held-out circuits?"*

Its score is `p1a_dev = |f_floor − (1 − z_e)|` — the agreement between a **forgetting fraction** and a **zero-input-edge fraction**. It is an **extinguishability** predictor. Its 4/6 result is therefore **not a negative result about learnability**; it is a partially successful answer to a different question.

**And the candidate definitions did not match.** The phase-2 screen (`scripts/phase2_pool_prefilter.py`) characterised the **group** `GNG557 = [12595, 12901]` (leg-2 ≈ 92, *"learn YES (20 Hz @1e-4)"*); the location cue and the P1 pair use the **single body** `GNG557 = [12595]`. **The screen characterized a two-neuron candidate; the acquisition protocol drove one of its members.** Whether the missing member is the cause of L_C's failure is untested.

**Two failures, one lesson:** the P1 result cannot be read as "Icarus cannot predict learnability" — it is evidence that **the predictor, the candidates and the question were mismatched**. G3 must fix all three, prospectively.

### 0.1 The owner's constraint, quoted

> *"Crucially, a failed predictor must not become an informal justification for excluding difficult cues. We need to understand the limits of predictability, not simply find a criterion that selects successful cases."*

This is a **design-integrity requirement**, and §6 specifies the mechanism that enforces it.

---

## 1. Objective

> **Determine, prospectively and on data never used to build it, whether Icarus learnability can be predicted from structural or computational properties computable before acquisition — and characterise the limits of predictability if it cannot.**

**Two possible outcomes, both valuable and both pre-specified:**
- **PREDICTIVE** — a predictor exists that meets the preregistered criterion on held-out cues.
- **NOT-PREDICTIVE (BOUNDED)** — no candidate predictor meets the criterion, **and the protocol characterises *why*, and what would be required to do better.**

**The second outcome is a scientific result about the substrate, not a failure of the protocol.** A bounded negative is the deliverable that prevents ICA-G2's boundary from becoming an unfalsifiable excuse.

## 2. Candidate predictors

**Requirement:** every candidate must be computable **from the frozen snapshot alone, before any acquisition run on that cue** — no simulation of the cue, no probe of the cue, no outcome data. A predictor that requires a run is not a *predictor*; it is a *measurement*.

### 2.1 Route-structure candidates (from the phase-2 screen — the most developed family)

| ID | Candidate | Definition | Prior evidence |
|---|---|---|---|
| **P-1** | `leg2_max` | max positive weight of any cue-1hop target's direct edges into MN9_L (10331) | expressers 92/96, non-expressers 0–5 — **a measured separation, screen thresholds not validated ones** |
| **P-2** | `coincident_leg1` | summed positive leg-1 weights of the cue group's members onto each strong-leg-2 (≥20) target | adopted only if the retrospective supported it; **MUST re-check for GNG610/GNG491, absent from the phase-2 table** |
| **P-3** | `strong_leg2_target_count` | number of targets with leg-2 ≥ 20 | untested as a standalone |
| **P-4** | `leg1_surplus` | min over strong-leg-2 targets of (leg-1 weight − 11), the measured single-kick firing reference | untested as a standalone |

### 2.2 Circuit-morphology candidates

| ID | Candidate | Definition | Rationale |
|---|---|---|---|
| **P-5** | `out_degree` | out-degree of the cue population in the frozen snapshot | degree-band matching was used in cue selection historically |
| **P-6** | `in_degree` | in-degree of the cue population | as above |
| **P-7** | `body_count` | number of bodies in the candidate definition | **directly tests the §0 candidate-definition hypothesis** — GNG557 group (2 bodies) vs single (1) |
| **P-8** | `target_diversity` | number of distinct cue-1hop partners | correlates with the measured `partners` field (8 / 37 / 37 in P1) |

### 2.3 Dynamics candidates (from the frozen snapshot, no acquisition)

| ID | Candidate | Definition | Rationale |
|---|---|---|---|
| **P-9** | `spike_response_rate` | cue population spike count at the frozen 200 Hz / 1000 ms, from a **pristine, plasticity-disarmed** probe | the separability measurement; **P-1's data already falsifies a naive "more spikes ⇒ learns" model** (L_D engages most, fails) — so this is included **as a falsifiable control predictor, expected to fail**, not as a serious hypothesis |
| **P-10** | `innate_mn9_hz` | MN9_L rate for the cue **before** acquisition | the U1 control shows a cue can be innately active at 72–79 Hz; a cue with innate activity confounds "retrieved" with "already firing" and must be excluded, not scored |

### 2.4 Predictors explicitly NOT carried forward

| Excluded | Reason |
|---|---|
| `p1a_dev` | It predicts **unlearnability**, not learnability (§0). Recomputed for **continuity** under P1's exact definitions and labelled as an unlearnability metric — **never presented as a learnability predictor** |
| Anything requiring an acquisition run | Not a predictor (§1) |
| `cosugar_c25` | It is an **outcome** measured after acquisition, not a structural property. **Its measured uniformity (83–85 Hz for L_C, L_D) is a finding about the drive→readout path, not a candidate cue property** |
| Any criterion fitted to the four known cues | Would be **post-hoc fitting**. §3 forbids it |

## 3. Development / validation separation

**This is the core methodological requirement and it is specified as a split, not as a hope.**

### 3.1 Split construction

- **Development set (DEV):** the cues whose acquisition outcomes are **already measured and already inspected** — GNG521 (L_A), GNG491 (L_B), GNG557 (L_C), GNG610 (L_D). **Their outcomes are known to the protocol author.** DEV exists only to *screen* candidates and *fit* thresholds.
- **Validation set (VAL):** cues that are **held out entirely** — never acquired, never screened, never measured — and are drawn from the population the predictor is meant to generalise to.

**The validation set must include cues whose expected outcome is NOT already known.** If every validation cue is likely to succeed, the predictor is trivially satisfied and the protocol has tested nothing.

### 3.2 Candidate selection — bounded, pre-registered, and **required to be diverse in outcome**

**At least 2 validation cues must be expected to FAIL acquisition** (on the development-set pattern), and **at least 2 expected to SUCCEED**.

**Rationale, and it is the reason this rule exists:** if validation contains only successes, a predictor that says *"acquire"* scores perfectly and has predicted nothing. **A predictor must discriminate.** The owner's constraint — *"a failed predictor must not become an informal justification for excluding difficult cues"* — is precisely the risk that a validation set of easy successes would institutionalise: the difficult cues get excluded, and the exclusion is then justified by a predictor that was never tested on them.

**How "expected failure" is determined without peeking:** from the **DEV** pattern plus **structural screening only** (route candidates P-1…P-8), on cues never acquired. **No validation cue may be acquired before the validation run.**

### 3.3 The exclusion rule — stated positively, not negatively

**The candidate pool for VAL is screened structurally, on published criteria only, BEFORE any validation run.** The screen must be:
- **frozen and committed** with the preregistration;
- **applied identically to every cue**, including DEV cues — so its selectivity is itself measurable;
- **recorded with the count of cues excluded and the reason for each exclusion**, and the **excluded list published in the verdict**, not deleted.

**A cue excluded by the structural screen is reported as `EXCLUDED-BY-SCREEN`, never as `FAILED`.** The distinction is the whole point: an excluded cue was never tested, and counting it as a failure would manufacture a negative result; counting it as a success would manufacture a positive one. **Excluded cues are reported, and the exclusion rate is itself a reported quantity.**

### 3.4 What the split forbids

- **No candidate may be added or dropped after seeing validation outcomes.** Candidate list is frozen with the preregistration.
- **No threshold may be moved after validation.** If the DEV-fitted threshold fails on VAL, that is the result.
- **No validation cue may be acquired during DEV.** Any such acquisition contaminates the split and the protocol stops and reports the contamination.
- **No outcome-based post-hoc subsetting** of VAL.

## 4. Evaluation

### 4.1 What constitutes a useful prediction

**A predictor is USEFUL iff, on the validation set, it satisfies ALL of:**

| ID | Criterion | Threshold | Rationale |
|---|---|---|---|
| **V1** | **Held-out discrimination** | ≥ 3 of 4 validation cues correctly classified, **with at least one of each outcome class represented in VAL** | a predictor that predicts one class is not a predictor |
| **V2** | **No false negatives on the "expected-fail" class** | 0 of the expected-fail cues predicted as acquirable | **directly enforces the owner's constraint** — a predictor that waves through cues that then fail cannot be used to exclude difficult cues |
| **V3** | **Threshold transferred, not refitted** | the DEV-fitted threshold is applied unchanged to VAL | a refitted threshold is a new predictor fitted on VAL |
| **V4** | **Predictor is computable pre-acquisition** | verified by inspection of the implementation | non-negotiable (§1) |
| **V5** | **Exclusion rate reported and bounded** | the screen's exclusion rate on VAL is reported; if it exceeds the DEV screen's exclusion rate by more than a preregistered margin, the result is **BOUNDED-BY-SCREEN**, not PREDICTIVE | a predictor that works only because the hard cases were filtered out is not predictive |

**V2 is the criterion that carries the owner's constraint into the mechanism.** It is deliberately asymmetric, and the asymmetry is the point: **the cost of a false positive (predicting acquisition for a cue that fails) is higher than the cost of a false negative**, because the downstream use of a predictor is to *exclude cues*, and an exclusion based on a false negative removes a cue that might have worked. **This asymmetry is preregistered, not chosen after seeing results.**

### 4.2 What happens if no predictor meets the criterion

**This is a first-class, pre-specified outcome — `NOT-PREDICTIVE (BOUNDED)`.**

On `NOT-PREDICTIVE (BOUNDED)`, the protocol must report:

1. **Every candidate predictor's held-out performance**, individually, including the ones that failed. **A failed candidate is a result, not an absence.**
2. **The limits of predictability, characterised** — specifically:
   - which candidate classes fail to separate the outcome classes at all (vs. which separate but transfer poorly);
   - whether the failures are **systematic** (e.g. all structurally-moderate cues fail) or **idiosyncratic** (no pattern);
   - **whether acquisition failure is predictable from any property available in the frozen snapshot**, or only from running the acquisition — stated as a bounded empirical claim, not as an impossibility theorem.
3. **The minimum additional information that would be required to predict better** — e.g. leg-2 route weight, leg-1 coincidence weight, or a short plasticity probe — with the cost of obtaining it.
4. **An explicit statement that no cue is excluded on predictor grounds**, and that ICA-G2's regime findings stand on their own.

**The verdict JSON must contain a `predictor_failed` field with the per-candidate breakdown. A protocol that can only emit PASS cannot honestly report a negative.**

### 4.3 The failure mode this design must avoid, restated as a check

> *"We need to understand the limits of predictability, not simply find a criterion that selects successful cases."*

**Preregistered check:** if the validation set ends up containing **no cue in the outcome class that the predictor fails on**, the protocol **reports `PREDICTIVE-INCONCLUSIVE`** rather than `PREDICTIVE` — because discrimination was never tested. This is a **fail-closed** verdict: it cannot be overridden by a high accuracy figure.

## 5. Controls and arms

| Arm | Purpose | Preregistered expectation |
|---|---|---|
| **DEV replay** | The four known cues, re-run under the G2 protocol, to establish DEV outcomes under the *current* protocol and fit thresholds | Reproduces G2; if it does not, **stop and report non-reproduction** |
| **VAL structural scan** | Compute all candidates P-1…P-10 for every VAL cue **before any acquisition** | Produces the pre-acquisition prediction table |
| **VAL acquisition** | The G2 protocol applied to VAL cues | Produces the ground-truth outcome |
| **VAL prediction** | Apply the DEV-fitted predictor to the pre-acquisition table | Produces the held-out prediction |
| **Screen-selectivity check** | Apply the structural screen to DEV cues and compare its exclusion rate to VAL's | Bounds V5 |
| **Null predictor** | A predictor that always predicts "acquires" | **Mandatory control.** If the null predictor meets V1, the criterion is too weak and the protocol reports `CRITERION-TOO-WEAK` — **this check is what stops V1 from being satisfied by a trivial rule** |
| **Anti-predictor** | A predictor that always predicts "does not acquire" | Same role, opposite class |

**The null and anti-predictor controls are what make V1 meaningful.** They must be run on the same VAL data and reported alongside.

## 6. How the "no informal exclusion" constraint is enforced mechanically

The owner's constraint must be a **mechanism**, not an intention. Four mechanisms:

1. **Structural screen is frozen before any run**, applied identically to DEV and VAL, with every exclusion published with its reason and its count. **Excluded cues are `EXCLUDED-BY-SCREEN` — never `FAILED`** (§3.3).
2. **V2 forbids false negatives on the expected-fail class** (§4.1). A predictor that cannot exclude difficult cues is not accepted, so it can never be used as an exclusion device.
3. **The null-predictor control** (§5) ensures a high accuracy figure cannot come from predicting one class.
4. **`NOT-PREDICTIVE (BOUNDED)` is a full, reportable outcome** with a mandatory characterisation of the limits of predictability (§4.2) — so a negative result **must produce an answer**, not a shrug.

**And the structural screen's exclusion rate is itself reported on DEV as well as VAL**, so its selectivity is a measured quantity rather than an invisible filter.

## 7. Endpoints and analysis

**Primary endpoint:** per-cue, on VAL — predicted class vs observed class, with the predictor's threshold transferred unchanged from DEV.

**Reported quantities:**
- per-candidate confusion matrix on DEV and on VAL;
- per-candidate held-out accuracy with exact Clopper–Pearson CIs (n is small; report the interval, not just the point);
- the **discrimination margin**: for continuous candidates, the separation between the acquired and non-acquired classes, reported per candidate — including for candidates that fail, because *how* they fail is the limits characterisation;
- the screen's exclusion rate on DEV and VAL;
- **the number of validation cues in each outcome class** — a direct check against §4.3.

**No significance testing on the primary endpoint.** With n≈4–8 validation cues the design estimates discrimination; it does not support a p-value implying more. **The null-predictor comparison is reported as a paired per-cue outcome list**, not as a test.

**Frozen analysis script committed before any run**, tested against synthetic positive, negative, inconclusive and malformed inputs — including the `PREDICTIVE-INCONCLUSIVE` and `CRITERION-TOO-WEAK` branches, so those paths are exercised before they are needed.

## 8. Seed discipline (specification only — no seeds drawn or accessed)

- **DEV seeds:** may reuse the G2 protocol's seeds — same protocol, same cells.
- **VAL seeds:** a **fresh, disjoint range** outside all prior seed spaces (dev/confirm/P6/P7 in 3,000,000–3,220,000; P7B screen in the 2,2xx,xxx range; P7B acq/l6b/l4b in the 2,4xx,xxx–2,6xx,xxx range; ICA-M1-1 Phase B in 3,400,000–3,420,000), and **disjoint from the G2 seed space**.
- **Whole expanded space** collision-checked against the cumulative registry — anchors alone are insufficient, because each harness's trial formula expands them and two anchors can collide after expansion.
- **Seeds verified from run artefacts** (the per-trial history JSONL records the real seed), never from launcher configuration.
- The derivation generator must be **executed and its output committed** before the preregistration is frozen.

## 9. Execution requirements (future decision — not authorized here)

Identical to G2 §9: preregistration frozen and committed first · analysis script committed and tested first · launcher injects seeds · harness sha256 pinned from post-commit on-disk bytes (autocrlf) · guard path exercised in the foreground before backgrounding · whole-space collision check re-run at launch · frozen analysis emits the verdict JSON and the document quotes it · **raw artefacts retained and whitelisted in git so they remain recoverable** · **independently reviewed and separately authorized**.

**Additional G3 requirement:** the **candidate predictor implementations must be committed and their outputs spot-verified against the frozen snapshot** before any acquisition run — so that the claim "computable before acquisition" is checkable, not asserted.

## 10. Limitations — what even a clean pass would not establish

| # | Even if PREDICTIVE, this does NOT establish |
|---|---|
| L1 | **General learning.** A predictor over a screened cue population is not a general-purpose learning theory |
| L2 | **Predictability outside the screened population.** The screen's own selectivity bounds the claim's scope, and V5 forces that bound to be reported |
| L3 | **Coverage.** 4 location cues, single readout, hard guard ceiling — nothing about the 7 distinct task cells |
| L4 | **Substrate identity of the location concept.** The location→cue binding is caller-side metadata |
| L5 | **Persistence.** Cross-execution persistence remains absent (ICA-G7) |
| L6 | **Any integration claim.** Substrate-only; contributes nothing to ICA-G8 |
| L7 | **That a predictor is useful for the tasks SiR actually needs** — the validation population is the screened cue population, not the Level 2 task population |
| L8 | **Causal necessity of the predicted structure.** A predictive correlation is not a mechanism. **Mechanism claims need the mechanism arms (ablation / route lesion), which this protocol does not include** |
| L9 | **That small-n validation suffices.** A handful of cues can mislead; the CIs are wide and must be quoted |
| L10 | **Reversal learning, multi-step retrieval, general episodic memory, unified-cognitive-loop properties** — none touched |
| L11 | **That the incumbent's 4/6 result was about learnability.** It was about unlearnability. **G3 does not overturn it; it asks a different question properly** |

## 11. Deliverable status

| Item | Status |
|---|---|
| G2 protocol specification | `docs/SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md` |
| G3 protocol specification | **THIS DOCUMENT — complete as a design** |
| Evidence requirements | `docs/SIR_G2_G3_EVIDENCE_REQUIREMENTS.md` |
| Statistical analysis plan | `docs/SIR_G2_G3_STATISTICAL_ANALYSIS_PLAN.md` |
| Gap traceability | `docs/SIR_G2_G3_GAP_TRACEABILITY.md` |
| Limitations register | `docs/SIR_G2_G3_LIMITATIONS_REGISTER.md` |

**Not authorized and not performed:** code modification · execution · seed access · freeze · authorization record · changes to Icarus `main` · Hybrid integration experiment · promotion of historical n=8 evidence.
