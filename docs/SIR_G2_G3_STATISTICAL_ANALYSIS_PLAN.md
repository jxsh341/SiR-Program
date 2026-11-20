# ICA-G2/G3 — Statistical Analysis Plan

**Status:** **DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION.** The frozen analysis script must be committed before any run; this document specifies what it must do.
**Applies to:** `docs/SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md`, `docs/SIR_G2_G3_G3_PROTOCOL_SPECIFICATION.md`
**Date:** 2026-11-16

---

## 1. Analysis principles (binding)

| # | Principle | Consequence |
|---|---|---|
| **P1** | **The rep is the unit of analysis.** Not the trial, not the probe point | Every verdict is per rep; aggregation happens exactly once, in the frozen script |
| **P2** | **Verdicts are non-aggregating.** A rep-level PASS is not a cell-level PASS until the cell rule is applied | `MIXED` is its own verdict, reported per rep, never folded into PASS |
| **P3** | **Trajectories, not endpoints.** The acquisition curve is the result | An endpoint pair cannot distinguish flat / rise / rise-peak-fall / slow-fall — three different mechanisms |
| **P4** | **No significance testing on the primary endpoint.** With n=4 the design estimates a rate, it does not test a difference | Exact CIs instead of p-values; a bare p-value would imply more than the design supports |
| **P5** | **The frozen analysis emits the tables; documents quote them.** Never hand-transcribed | The verdict JSON is the single source of truth |
| **P6** | **Negative and regression results are reported as trajectories across all probe points** | This is a standing user preference for this substrate |
| **P7** | **Incomplete artifacts are never a verdict.** A partial result is a progress note | The analyzer must distinguish PASS / NEGATIVE / MIXED / INCONCLUSIVE / INCOMPLETE / MALFORMED |
| **P8** | **A criterion that a null predictor can satisfy is too weak and must be reported as such** | The null and anti-predictor controls run on the same data |

---

## 2. G2 analysis plan

### 2.1 Endpoints

**Primary (per cue × definition × dose × drive × rep):**
1. `acquired` — composite of A1–A6 (G2 §4)
2. `cue_alone_hz` at the preregistered retrieval point
3. `acq_curve` — cue-alone readout at **every** preregistered probe point

**Secondary:** `footprint_sha256`, `n_edges`, `partners`, `zero_input_edges`, `z_edges`; `p1a_dev` and `f_floor` recomputed under **P1's exact definitions** and labelled *unlearnability metrics*; per-trial `weight_hash` trajectory; per-probe `n_spikes`, `mn9_hz`.

**Tertiary (G3 inputs):** the structural route census (§5).

### 2.2 Cell-level verdicts

| Verdict | Rule |
|---|---|
| **ACQUIRED-RELIABLE** | ≥ 3 of 4 reps ACQUIRED, **and** all 4 reps pass the guard and no-learning controls |
| **ACQUIRED-VARIABLE** | exactly 2 of 4 reps ACQUIRED |
| **NOT-ACQUIRED** | 0 or 1 of 4 reps ACQUIRED |
| **MIXED** | any split not covered above — reported per rep, **never aggregated into PASS** |
| **INVALID** | any rep missing a mandatory evidence item, or a control failure invalidating the cell | **Invalid cells are reported, not dropped** |

**Every cell's rep-level outcomes are published**, including the cells not selected as mandatory. **Selective reporting of favourable cells is the failure mode this rule exists to prevent.**

### 2.3 Acquisition fraction and uncertainty

- **Acquisition fraction** per cell = reps ACQUIRED / reps valid.
- **Exact Clopper–Pearson 95% CI** on every fraction. **Report the interval, never the bare proportion.**
- **With n=4, the interval is wide.** This is stated in the output, not just in prose: the verdict JSON must carry the CI alongside every fraction.

### 2.4 Reliability and latency

- **Reliability** = acquisition fraction with CI (above).
- **Acquisition latency** = the probe point at which cue-alone first crosses 41.5 Hz, from the full curve. **Reported as a per-rep trajectory, not an endpoint.**
- **Within-cue variance** in `cue_alone_hz` at the retrieval point, across reps.
- **A cue with high mean and high variance is ACQUIRED-VARIABLE** and must never be described as "reliable" — this is precisely what a bare success count hides, and why P1's n=2 could not have distinguished the two.

### 2.5 Factor contrasts

**Dose (H2-3):** acquisition fraction and the full cue-alone trajectory across the 3 dose levels per cue. **The shape is named** — flat / rise / rise-peak-fall / slow-fall — and the shape is the result, not the endpoint.

**Candidate definition (H2-2):** within-cue, matched-dose, matched-drive comparison of `single` vs `group`. **Reported as paired per-rep outcomes with the discordant pairs listed.** **No p-value** — at n=4 per cell this is directional evidence, and a p-value would imply a powered comparison that was not run.

**Drive configuration (H2-6):** within-cue, matched-dose comparison across the 2 drive levels. Same reporting discipline.

**Cue identity (H2-1):** the between-cue comparison is **descriptive**, with per-cue fractions and CIs. No omnibus test.

### 2.6 Pre-registered interpretation order for any null

**If a cue fails to acquire at every preregistered dose**, the check order is:

1. **Guard or threshold artefact** — did the guard fire; is the readout at the threshold; is the substrate pristine
2. **Candidate-definition artefact** — the §0.3 mismatch: was the characterised group driven, or one member
3. **Leg-2 route absence** — is there a strong-leg-2 target at all (P-1)
4. **Plasticity mechanism insufficient** — the remaining explanation

> **The fourth explanation may not be concluded without recording that the first three were checked and what each returned.**

**This converts "it failed" from an excuse generator into a falsifiable diagnostic sequence.** The interpretation order is frozen with the preregistration, and the verdict JSON records each check's outcome.

### 2.7 Reproduction gate

The mandatory incumbent cells (G2 §3.2) are **reproduction checks**:

| Cell | Must reproduce |
|---|---|
| L_A group, 20 trials, incumbent drive | the ICA-M1-1 acquisition (84.0 Hz, `retrieved == True`) |
| L_B single, 20 trials, incumbent drive | the P1 acquisition (72/77, 72/67 Hz) |
| L_C single, 20 trials, incumbent drive | the P1 **failure** (8/9, 3/6 Hz) |
| L_D single, 20 trials, incumbent drive | the P1 **failure** (33/22, 14/25 Hz) |

**If a mandatory cell does not reproduce, the protocol stops and reports the non-reproduction.** Treatment cells are **not** interpreted against an unreproduced baseline — and the stop is not a "proceed anyway" judgement.

### 2.8 Multiplicity

**No significance testing on the primary endpoint**, so there is no per-test multiplicity to correct. **The multiplicity that matters is selective reporting**, addressed by:
- the preregistered cell list;
- mandatory publication of every cell's rep-level outcomes, including non-mandatory cells;
- the verdict JSON carrying a `cells_preregistered` list and a `cells_reported` list, which must match.

**A mismatch between `cells_preregistered` and `cells_reported` is a FAIL of the analysis script, not a reporting choice.**

---

## 3. G3 analysis plan

### 3.1 Split construction

- **DEV** = the four cues with already-measured, already-inspected outcomes (GNG521, GNG491, GNG557, GNG610). Used **only** to screen candidates and fit thresholds.
- **VAL** = held-out cues, **never acquired, never screened, never measured** before the validation run.

### 3.2 Candidate evaluation

For each candidate P-1…P-10, on DEV then on VAL:

| Quantity | Definition | Reported |
|---|---|---|
| **Confusion matrix** | predicted class × observed class | per candidate, DEV and VAL |
| **Held-out accuracy** | correct / n | **with exact Clopper–Pearson 95% CI** |
| **Discrimination margin** | separation between the acquired and non-acquired classes | per candidate, **including for failing candidates** — *how* they fail is the limits characterisation |
| **Transfer delta** | DEV accuracy − VAL accuracy | per candidate |
| **Screening separation** | min/max of the candidate per outcome class | per candidate |

**A failed candidate is a result, not an absence.** Every candidate appears in the verdict with its numbers, including the ones that fail.

### 3.3 The usefulness criterion (V1–V5)

**A predictor is USEFUL iff all of:**

| ID | Criterion | Threshold |
|---|---|---|
| **V1** | Held-out discrimination | ≥ 3 of 4 VAL cues correctly classified, **with at least one of each outcome class in VAL** |
| **V2** | **No false negatives on the expected-fail class** | **0** of the expected-fail cues predicted as acquirable |
| **V3** | Threshold transferred | the DEV-fitted threshold applied unchanged to VAL |
| **V4** | Computable pre-acquisition | verified by implementation inspection |
| **V5** | Exclusion rate bounded | VAL screen exclusion rate ≤ DEV screen exclusion rate + a preregistered margin; otherwise **BOUNDED-BY-SCREEN** |

**V2 is deliberately asymmetric.** The downstream use of a predictor is to *exclude cues*; a false negative removes a cue that might have worked. **This asymmetry is preregistered, not chosen after seeing results.**

### 3.4 Verdict logic (complete, fail-closed)

```
if VAL lacks any expected-fail cue          -> PREDICTIVE-INCONCLUSIVE
elif VAL lacks any expected-succeed cue      -> PREDICTIVE-INCONCLUSIVE
elif null predictor satisfies V1             -> CRITERION-TOO-WEAK
elif no candidate satisfies V1..V5           -> NOT-PREDICTIVE (BOUNDED)
elif VAL screen exclusion exceeds V5 bound   -> BOUNDED-BY-SCREEN
else                                          -> PREDICTIVE
```

**Every branch is exercised by a synthetic test before any run.** The analyzer must be tested against synthetic **positive, negative, MIXED, inconclusive and malformed** inputs — the standing rule that a partial run must be able to make progress.

**`NOT-PREDICTIVE (BOUNDED)` is a full outcome** and must carry:
1. every candidate's held-out performance, individually;
2. the limits characterisation — which candidate classes fail to separate at all vs. separate but transfer poorly; whether failures are systematic or idiosyncratic; whether acquisition failure is predictable from any property available in the frozen snapshot, stated as a **bounded empirical claim, not an impossibility theorem**;
3. the minimum additional information that would be required to predict better, with its cost;
4. an explicit statement that **no cue is excluded on predictor grounds**.

### 3.5 Exclusion accounting

| Category | Meaning | Counted as |
|---|---|---|
| `ACQUIRED` | acquired, outcome measured | a result |
| `NOT-ACQUIRED` | not acquired, outcome measured | a result |
| `EXCLUDED-BY-SCREEN` | never run — excluded by the frozen structural screen | **not a result; published with reason** |

**Exclusion rate reported on DEV and VAL.** A predictor that works only because the hard cases were filtered out is **not** predictive — that is V5, and it is checked mechanically.

### 3.6 No significance testing

**n ≈ 4–8 validation cues.** The design estimates discrimination; it does not support a p-value implying more. The null-predictor comparison is a **paired per-cue outcome list**, not a test.

---

## 4. Frozen analysis script requirements

1. **Committed before any run**, and **the commit precedes result unblinding** — that order is recorded in the preregistration.
2. **Tested** against synthetic positive, negative, MIXED, inconclusive, malformed and incomplete inputs.
3. **The only component that emits verdicts.** Documents quote its output.
4. **Fails loudly on incomplete artifacts** — a missing trial, a short JSONL, or a missing control raises rather than silently computing a value.
5. **Asserts non-empty scope before reporting.** A check whose filter matches zero targets emits a clean verdict from no evidence — indistinguishable from a real pass, and worse than no check because it manufactures confidence. **Assert the expected scope first.**
6. **Emits the full table set**: per-rep outcomes, per-cell verdicts, fractions with CIs, trajectories, control results, the exclusion list, the null/anti-predictor results, and `cells_preregistered` vs `cells_reported`.
7. **Verdicts are written to a tracked verdict JSON** with a filename the repo will not ignore. **After editing `.gitignore`, verify one verdict path is un-ignored and one raw path is still ignored — before staging.** Unwind a bad staging with `git reset --soft HEAD~1`; **never amend.**
8. **A claim-inventory regression check**: previously-corrected values become regression entries carrying the corrected values, and the audit sweeps the inventory on every run. When reintroduction-scanning, **strip erratum/correction asides first** — the correction's own description of the old value trips its own guard otherwise.

---

## 5. What the analysis plan explicitly does NOT do

- **No pooling across cues** to manufacture a success rate.
- **No replacing failed reps** with new ones — an excluded rep is reported as excluded.
- **No post-hoc subsetting** of VAL by outcome.
- **No refitting** of a threshold on VAL.
- **No hand-transcription** of numbers into any document.
- **No interpretation of a partial result** as a verdict.
- **No significance test on the primary endpoint**, and **no p-value presented as establishing a difference** where the design only estimates a rate.

---

## 6. Reporting format

The standing user preference for this substrate, applied here:

> **Report negative and regression results as trajectories across all probe points (both readout conditions, every rep), never as endpoint verdicts alone.** The user expects side-by-side trajectories in the close-out report as a standing format.

Every close-out document for G2/G3 must therefore carry:
1. **Side-by-side trajectories** for every cue, across all dose levels and drive configurations, with both cue-alone and co-sugar traces;
2. **A per-rep outcome table** (never only aggregates);
3. **A verification-status table** stating, for every result, its verification level (programmatically verified / checkpoint-verified / weight-hash-verified / census-verified) — with **NOT-TESTED items appearing as first-class rows**;
4. **A plain paragraph naming what has not been vigorously checked**;
5. **A next-steps section in execution order**;
6. **A claim audit** run against raw records before the document is called final — re-deriving every numeric claim from the data, never re-reading prose as evidence.
