# ICA-G2 — Acquisition Regime Protocol Specification

**Status:** **DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION.** No code written, no seeds drawn or accessed, no run performed, no freeze.
**Workstream:** 1 of 4 (Icarus capability → trust arbitration → unified integration → Level 2 validation)
**Gap addressed:** ICA-G2 (evidence from `docs/SIR_WORKSTREAM1_ICARUS_CAPABILITY_REQUIREMENTS.md` §4)
**Level 2 bar item:** *replicated acquisition beyond the single characterised configuration* (`docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` Branch 5)
**Date:** 2026-11-16
**Decision origin:** owner's authorization of protocol design only, 2026-11-16.

---

## 0. What the design must explain, and what it must not assume

The owner directed: *"Do not assume that increasing the dose solves the problem. That is a hypothesis to investigate, not a design premise."*

**This protocol therefore treats dose as one factor among several, crossed with cue identity, stimulus configuration and candidate definition — and it explicitly withholds any prior belief about which factor is responsible.**

### 0.1 The measured starting position (re-derived, not summarised)

From `results/phase7b/P1_VERDICT.json`, `results/ica_m1/{association,separability}.json`, and `docs/ICA_M1_PREREG.md`:

| Cue | Location | Bodies driven | Acquisition (P1, 20 trials) | cue-alone readout | Separability engagement (spikes) |
|---|---|---|---|---|---|
| GNG521 | **L_A** | `[15957, 16327]` | **acquired** (ICA-M1-1 Phase C, n=1) | 84.0 Hz | 488 / 533 / 437 |
| GNG491 | **L_B** | `[14094]` | **acquired** (2/2 reps) | 72/77, 72/67 Hz | 287 / 295 / 263 |
| GNG557 | **L_C** | `[12595]` | **FAILED** (0/2 reps) | 8/9, 3/6 Hz | 213 / 197 / 203 |
| GNG610 | **L_D** | `[128102]` | **FAILED** (0/2 reps) | 33/22, 14/25 Hz | 415 / 503 / 547 |

**Threshold:** `RETRIEVAL_HZ = 41.5` (MN9_L, frozen, `fly/api.py:42`).

### 0.2 Three findings that shape the design

**(a) Engagement magnitude is NOT the mechanism.** L_D engages *most* of the four (415–547 spikes) and fails; L_B engages *least* of the three P1 cues (263–295) and succeeds. **A dose-response model in which "more engagement ⇒ more learning" is already falsified by the existing data.** Any design premised on it is dead on arrival.

**(b) Co-drive reaches the readout for every cue.** `cosugar_c25` = 83/82 Hz (L_B), 83/84 Hz (L_C), 84/85 Hz (L_D) — all within the frozen band [78, 88]. **The sugar→MN9_L pathway is intact for all three.** What differs is the *cue-alone* pathway, i.e. whether the acquired association can carry the cue to the readout by itself.

**(c) The prior predictor never tested learnability.** `scripts/phase7b_analysis.py` docstring, verbatim: *"does footprint accessibility predict **unlearnability** on held-out circuits?"* The score `p1a_dev = |f_floor − (1 − z_e)|` compares a **forgetting fraction** to a **zero-input-edge fraction**. It is an *extinguishability* predictor. **Its 4/6 result is not evidence about learnability at all** — it is a different question, answered imperfectly. ICA-G3 must build a learnability predictor; it must not inherit this one.

### 0.3 The candidate-definition mismatch — a hypothesis, not a conclusion

`scripts/phase2_pool_prefilter.py` records the **group** `GNG557 = [12595, 12901]` with leg-2 ≈ 92 and *"learn YES (20 Hz @1e-4)"*. But the location cue and the P1 pair use **GNG557 = [12595]` — a single neuron**.

**A structural screen characterized a two-neuron candidate; the acquisition protocol drove one of its members.** Whether the missing member is the cause of L_C's failure is **untested** and is exactly what this protocol is designed to determine. It is stated here as a **hypothesis to be tested, not a defect to be assumed** — the group's recorded 20 Hz is itself below the 41.5 Hz threshold, so the group is not known to succeed either.

**Design consequence:** the candidate definition (single body vs. group) must be a **crossed factor**, not a fixed choice.

---

## 1. Objective

> **Establish the conditions under which Icarus reliably acquires and retrieves location associations — separating the contributions of cue identity, candidate definition, stimulus configuration and dose — and define successful acquisition independently of representational separability.**

## 2. Hypotheses (all preregistered, all falsifiable)

| ID | Hypothesis | Falsified by |
|---|---|---|
| **H2-1** | Acquisition success depends on the **cue population**, not on the location concept: a cue population either supports acquisition or it does not | A cue population acquiring in one condition and failing in another at matched dose |
| **H2-2** | **Candidate definition is load-bearing**: driving the full characterised group differs from driving a single member | L_C `[12595]` and L_C group `[12595, 12901]` producing the same acquisition outcome at matched dose |
| **H2-3** | **Dose is sufficient for at least one currently-failing candidate** — i.e. the 20-trial failure was a dose artefact, not a structural limit | GNG557 or GNG610 failing to acquire at the highest preregistered dose |
| **H2-4** | **Acquisition success predicts reliable cue-alone retrieval above 41.5 Hz** — acquisition and retrieval are one capability, not two | An acquired association failing cue-alone retrieval at its preregistered retrieval point |
| **H2-5** | **Acquisition reliability is bounded and measurable** — the outcome is reproducible within a cue across fresh seeds | A cue acquiring in some reps and not others with no systematic pattern |
| **H2-6** | **Stimulus configuration matters independently of dose** (drive rate or co-drive composition) | Identical outcomes across all preregistered drive configurations at matched dose |

**H2-3 is explicitly a hypothesis, not a design premise.** If it fails — if L_C and L_D fail at every preregistered dose — the conclusion is a **characterised structural limit**, not a protocol failure.

## 3. Design

### 3.1 Factors

| Factor | Levels | Notes |
|---|---|---|
| **Cue population** | GNG521 (L_A), GNG491 (L_B), GNG557 (L_C), GNG610 (L_D) | 4 levels; the full set of characterised location cues |
| **Candidate definition** | `single` (as in ICA-M1-1 / P1), `group` (as in the phase-2 screen, where a group is defined) | 2 levels. **Applied only where a characterised group exists** (GNG557 `[12595, 12901]`; GNG521 is already `[15957, 16327]`). Documented per cue; where no group is characterised, the level is `n/a` and recorded as such — **not silently dropped** |
| **Dose** | 20, 40, 80 trials | 3 levels; 20 is the incumbent (P1, ICA-M1-1). **60 = no dose escalation beyond this** |
| **Drive configuration** | `sugar_R@200Hz` (incumbent), `sugar_R@200Hz + 1000 ms post-cue window` | 2 levels. **No stimulus broadening**: cue rate stays 200 Hz, probe duration stays 1000 ms, and the **150,000 spikes/trial stability guard remains the hard ceiling** (it fired at 163,356 in the recorded full-drive attempt) |
| **Replicate** | 4 fresh seeds per cell | 4 reps — the floor for a reliability estimate without treating reps as independent-of-condition |

### 3.2 Cell structure

Full crossing of cue × candidate-definition × dose × drive is **partially crossed by design** (candidate definition and drive are not available for every cue). The preregistration must state the **exact cell list** before any run, with the partial-crossing rationale recorded — **not resolved after seeing results**.

**Minimum mandatory cells** (the protocol cannot proceed without these):

| Cue | Definition | Dose | Drive | Why mandatory |
|---|---|---|---|---|
| L_A | group (incumbent) | 20 | incumbent | incumbent reference — must reproduce |
| L_B | single | 20 | incumbent | incumbent reproducer — the one P1 cue that acquired |
| L_C | single | 20 | incumbent | **must reproduce the failure** |
| L_D | single | 20 | incumbent | **must reproduce the failure** |
| L_C | group | 20 | incumbent | **tests H2-2 directly** |
| L_C | single | 80 | incumbent | **tests H2-3** |
| L_D | single | 80 | incumbent | **tests H2-3** |
| L_A | group | 20 | variant drive | **tests H2-6** |

**Interpretive rule (preregistered):** the incumbent cells are **reproduction checks**, not treatment conditions. If L_C/L_D do not reproduce their failure at dose 20, the protocol **stops and reports the non-reproduction** — it does not proceed to interpret the treatment cells against an unreproduced baseline.

### 3.3 Controls (mandatory, every cue)

| Control | Purpose | Frozen criterion |
|---|---|---|
| **C-pristine** | Cue alone, no acquisition, on a fresh substrate | `readout_hz < 41.5` for every location cue (ICA-M1-1 measured 0.0 Hz for all four) |
| **C-wrong-cue** | Present a **never-acquired** cue after acquisition | `readout_hz < 41.5` and `retrieved == False` |
| **C-cosugar** | Cue + drive co-present | `readout_hz` within [78, 88] (the frozen band P1 used) |
| **C-no-learning** | Identical protocol, plasticity **disarmed** | `readout_hz < 41.5`; weight hash unchanged |
| **C-guard** | Stability guard | No `LifecycleError`; no trial exceeds 150,000 spikes |

**C-cosugar is the critical control** and is what distinguishes a *plasticity* failure from a *routing* failure: the measured `cosugar_c25` of 83–85 Hz for L_C and L_D already shows the drive→readout path works for both. **A failure at cue-alone with intact co-sugar is specifically a plasticity/leg-1-leg-2 failure**, not a wiring failure.

### 3.4 Endpoints

**Primary (per cue × definition × dose × drive × rep):**
1. `acquired` — `present_cue(cue)` at the preregistered retrieval point → `readout_hz ≥ 41.5` **and** `retrieved == True` **and** `weight_hash ≠ pristine_hash` **and** footprint `n_edges > 0`
2. `cue_alone_hz` at the retrieval point
3. `acq_curve` — cue-alone readout at **every** preregistered probe point (not just the endpoint), because **an endpoint pair hides the shape** (flat vs rise-peak-fall vs slow-fall are three different mechanisms)

**Secondary:**
4. `footprint_sha256`, `n_edges`, `partners`, `zero_input_edges`, `z_edges` — the P1 census fields, so results are directly comparable to the incumbent
5. `p1a_dev` and `f_floor` — recomputed under the *same definitions as P1* for continuity, **explicitly labelled as unlearnability metrics, not learnability metrics**
6. `weight_hash` trajectory per trial (the change-detection primitive)
7. `n_spikes`, `mn9_hz` per probe — the separability fields

**Tertiary (G3 inputs):**
8. Structural census of each cue's route into MN9_L: leg-1 weight sums, leg-2 max positive weight, coincident leg-1 onto strong-leg-2 targets, degree in/out — **computed from the frozen snapshot, no simulation** (§5 of ICA-G3)

## 4. Successful acquisition — defined independently of separability

> **The owner required that "what constitutes successful acquisition" be defined independently of representational separability.**

**Definition (preregistered, per cue × definition × dose × drive × rep):** a rep is **ACQUIRED** iff **all** of:

- **A1** `acquire()` returned an id, a footprint with `n_edges > 0`, and `weight_hash ≠ pristine`
- **A2** the stability guard did not fire at any trial
- **A3** `present_cue(cue)` at the preregistered retrieval point gives `readout_hz ≥ 41.5`
- **A4** `present_cue(cue)` at that point reports `retrieved == True`
- **A5** the **wrong-cue control** at that point gives `readout_hz < 41.5` and `retrieved == False`
- **A6** the **no-learning control** (same protocol, plasticity disarmed) gives `readout_hz < 41.5` and `weight_hash == pristine`

**Separability is NOT part of this definition.** A cue may be perfectly separable and fail acquisition (L_C, L_D). A cue may be acquired and poorly separable. **The two properties are orthogonal and the verdict is reported per property.**

**Aggregate verdicts (non-aggregating per rep, per the standing rule):**

| Verdict | Condition |
|---|---|
| **ACQUIRED-RELIABLE** | ≥ 3 of 4 reps ACQUIRED, **and** all 4 reps pass the guard and no-learning controls |
| **ACQUIRED-VARIABLE** | 2 of 4 reps ACQUIRED |
| **NOT-ACQUIRED** | 0 or 1 of 4 reps ACQUIRED |
| **MIXED** | reps split across arms in a way not covered above — reported per rep, **never aggregated into PASS** |

**Explicitly:** a rep-level verdict is the result. `MIXED` is its own verdict, not a partial PASS.

## 5. Reliability measurement

**Acquisition reliability** = fraction of reps ACQUIRED, reported **with its binomial confidence interval** (Clopper–Pearson, exact) — never as a bare proportion.

**Acquisition latency** = the probe point at which cue-alone first crosses 41.5 Hz, from the full `acq_curve`. Reported as a trajectory, not an endpoint.

**Variance decomposition:** within-cue across-rep variance in `cue_alone_hz` at the retrieval point. A cue with high mean and high variance is **ACQUIRED-VARIABLE**, and must not be described as "reliable" — this is the failure mode that a bare success count hides.

**Why n=4:** P1 used n=2, which cannot distinguish "reliable" from "variable" — and L_C/L_D's two reps both failed while L_B's two both succeeded, which is *suggestive* but not sufficient to characterise a reliability boundary. n=4 with exact CIs is the smallest design that can honestly use the words reliable and variable. **This is a floor, not a claim of adequate power** — §7 states what n=4 cannot establish.

## 6. Required evidence — the six-item substrate-participation requirement

**Mandatory for every rep of every cell.** An arm that does not produce all six items is **INVALID**, not "PASS-with-caveats".

| # | Item | Icarus-specific realisation |
|---|---|---|
| **1** | Actual substrate identity | `API_VERSION` = 1.1.0, `SCHEMA_VERSION` = 1, **pristine weight hash `384406e9278ae0c0`** (frozen), snapshot `run-007`, and the cue's body IDs **as actually driven** |
| **2** | Manipulation requested | The exact cell parameters — cue bodies, drive bodies, dose, drive config, plasticity armed |
| **3** | Manipulation applied | `acquire()` returned `{id, footprint_sha256, n_edges, weight_hash}`; the guard log shows no firing; the trial count matches the requested dose |
| **4** | Resulting state or content | The acquired footprint census (`n_edges`, `partners`, `zero_input_edges`, `z_edges`, `footprint_sha256`) and the per-trial `weight_hash` trajectory |
| **5** | **Evidence that the intended state reached the consumer** | **The cue-alone retrieval measurement itself**: `present_cue(cue)` → `readout_hz`, `retrieved`, `confidence`, `association_id` **matching the id returned by `acquire()`**, plus the wrong-cue and no-learning controls at the same point. **Item 5 is what the incumbent evidence lacks** — it is the item that catches a manipulation that never reached the computation |
| **6** | Outcome against ground truth | Cue-alone `readout_hz` vs the frozen 41.5 Hz threshold; and, for the retrieval claim, that the **retrieved association id equals the acquired association id** |

**Additional Icarus-specific mandate — a real-substrate marker must be present.** Every rep's record must carry a marker that **cannot be produced by a stand-in**: `footprint_sha256`, `weight_hash` ≠ pristine, `readout_hz` with sub-threshold precision, and the acquired `association_id`. **A fixed value across reps for a cue that should carry per-rep content is the signature of a stand-in** and must fail item 1.

**And the symmetric control that a stand-in cannot satisfy:** the **no-learning control** (plasticity disarmed) must yield `readout_hz < 41.5` and an unchanged weight hash. A stand-in that returns a hard-coded location **fails this control**.

## 7. Statistical analysis plan (summary; full plan in `docs/SIR_G2_G3_STATISTICAL_ANALYSIS_PLAN.md`)

- **Primary unit:** the rep (cue × definition × dose × drive × rep).
- **Primary comparison:** acquisition fraction per cell with exact Clopper–Pearson CIs; **no null-hypothesis significance test on the acquisition fraction** — with n=4 the design estimates a rate, it does not test a difference.
- **Dose response:** acquisition fraction and cue-alone readout *trajectory* across the 3 dose levels per cue. **Reported as a trajectory, with the shape named** (flat / rise / rise-peak-fall / slow-fall). **The endpoint alone cannot distinguish a structural limit from a slow rise.**
- **Candidate-definition comparison (H2-2):** within-cue, matched-dose, matched-drive comparison of `single` vs `group`. With n=4 per cell this is **directional evidence, not a powered test** — reported as paired per-rep outcomes with the discordant pairs listed, never as a p-value implying more.
- **Retained controls:** all five controls reported per cell, with failures listed as first-class results.
- **Multiplicity:** no significance testing on the primary endpoint; the multiplicity that matters is **selective reporting**, addressed by the preregistered cell list and the mandatory full reporting of every cell including the non-mandatory ones.
- **Pre-registered interpretation order for any null:** if a cue fails at every dose, the check order is (1) guard or threshold artefact → (2) candidate-definition artefact (the §0.3 mismatch) → (3) leg-2 route absence → (4) plasticity mechanism insufficient. **The last explanation may not be concluded without recording that the earlier ones were checked.** This converts "it failed" from an excuse generator into a falsifiable diagnostic sequence.

## 8. Seed discipline (specification only — no seeds drawn or accessed)

**No seeds are drawn, generated, or accessed by this document.** The following is the *requirement* the eventual protocol must satisfy:

- Seeds must come from a **fresh, disjoint range** outside all prior seed spaces. **Known prior ranges:** dev/confirm/P6/P7 spaces in **3,000,000–3,220,000**; P7B screen in the 2,2xx,xxx range; P7B acq/l6b/l4b in the 2,4xx,xxx–2,6xx,xxx range; **ICA-M1-1 Phase B in 3,400,000–3,420,000** (`Random(20261112)`).
- The **whole expanded seed space** must be collision-checked against the cumulative registry — not just the anchor seeds. Each harness's own trial-index formula expands the anchor set, and two anchors can collide **after** expansion. This is the standing rule.
- **Verify the seeds actually used from the run artefacts** (the per-trial history JSONL records the real seed), never from launcher configuration.
- The derivation generator must be **executed and its output committed** — a registration that *composes* plausible seeds while citing a generator that never ran is stated-procedure-vs-executed-procedure drift.

## 9. Execution requirements (for the future execution decision — not authorized here)

1. Preregistration frozen and committed **before** any run.
2. Analysis script committed **before** any run, tested against synthetic positive, negative, MIXED and malformed inputs.
3. Launcher injects the frozen seeds; **harness sha256 pinned from post-commit on-disk bytes** (autocrlf rewrites working-tree files to CRLF at commit and changes the hash).
4. Guard path invoked once in the foreground before backgrounding (a module-scope `NameError` in a guard produces zero artefacts).
5. Background runs; **seeds verified from artefacts**; whole-space collision check re-run at launch.
6. Frozen analysis emits the verdict JSON; **the document quotes the emitted tables, never hand-transcribed summaries**.
7. **Raw artefacts retained** — the n=8 precedent shows what is lost when `results/*` is gitignored without whitelisting: raw JSONs **NOT RECOVERABLE**, authorization **DISPUTED**, and the work **deliberately not promoted to `main`**. This protocol must not reproduce that.
8. **Independently reviewed and separately authorized** — the Branch 5 condition for a Level 2-relevant claim.

## 10. Limitations — what even a clean pass would not establish

| # | Even if every cell passes, this does NOT establish |
|---|---|
| L1 | **General learning.** A characterised cue set that acquires is not a general-purpose learner; P1's negative predictor result is a measured boundary, not a solved problem |
| L2 | **Predictability.** G2 establishes the regime; it does not establish that the regime is predictable. That is G3's question, and it may have a negative answer |
| L3 | **Coverage at task scale.** 4 cues, single readout, hard guard ceiling — this says nothing about the 7 distinct task cells Level 2 would need |
| L4 | **Substrate identity of the location concept.** The location→cue binding is **caller-side metadata**; the substrate signals "retrieved/not", not "which location" |
| L5 | **Persistence.** Per-call stateless by design; cross-execution persistence remains absent (ICA-G7) |
| L6 | **Any integration claim.** G2 is a **substrate-only** protocol. It contributes nothing to a real-Icarus task-level arm (ICA-G8) |
| L7 | **Reversal learning.** Measured negative; not addressed here |
| L8 | **Multi-step or compositional retrieval.** One readout, one association per cue |
| L9 | **That n=4 suffices.** Four reps estimates a rate with wide CIs. **A wider interval than the observed difference is a real possibility, and a null result at n=4 is not evidence of impossibility** |
| L10 | **Cross-substrate contribution.** Nothing here touches the ALS, the coordinator, or the trust question |

## 11. Deliverable status

| Item | Status |
|---|---|
| G2 protocol specification | **THIS DOCUMENT — complete as a design** |
| G3 protocol specification | `docs/SIR_G2_G3_G3_PROTOCOL_SPECIFICATION.md` |
| Evidence requirements | `docs/SIR_G2_G3_EVIDENCE_REQUIREMENTS.md` |
| Statistical analysis plan | `docs/SIR_G2_G3_STATISTICAL_ANALYSIS_PLAN.md` |
| Gap traceability | `docs/SIR_G2_G3_GAP_TRACEABILITY.md` |
| Limitations register | `docs/SIR_G2_G3_LIMITATIONS_REGISTER.md` |

**Not authorized and not performed:** code modification · execution · seed access · freeze · authorization record · changes to Icarus `main` · Hybrid integration experiment · promotion of historical n=8 evidence.
