# THE ACCEPTANCE INSTRUMENT'S ACCURACY BUG — THE MOST IMPORTANT FINDING OF THE EXECUTION

**Date:** 2026-12-05
**THE KIND OF EVIDENCE THIS IS:** A DEFECT IN THE INSTRUMENT, NOT IN THE EXPERIMENT. **The experiment ran correctly. The instrument that measures it computes the wrong number.**
**Why this document exists:** the experimental arm completed 96 of 96 units with zero failures. **The reported probe accuracy is exactly 0.5 in every one of them — and 0.5 is the majority-class rate, which is the baseline a null result would sit on.** So the reported result reads as a clean, undramatic null. **That reading is an artefact of a one-character bug, and the corrected numbers show a signal.**

---

## 1. THE BUG

**IN FIVE FUNCTIONS, NINE OCCURRENCES, ALL THE SAME COMPARISON.** In `prototypes/sir_ice_harness.py`:

```python
# THE ACCURACY:
sum(1 for r in rows if r["decision"] == r["correct"]) / len(rows)
# IT SHOULD BE:
sum(1 for r in rows if r["decision"] == r["expected"]) / len(rows)
```

| the place | the line | the endpoint it feeds |
|---|---|---|
| **`Harness._probe_block`** | the `accuracy` field of every probe block | the recorded probe accuracy |
| **`learning_endpoint`** | the `before` and `after` (2 occurrences) | **L1** — the learning claim |
| **`retention_endpoint`** | the `before`, the `after` and the `pristine` (3 occurrences) | **R3, R3_drop, R3_vs_pristine_restore** — the retention claim |
| **`adaptation_endpoint`** | the `before` and the `after` (2 occurrences) | **A1, A4** — the adaptation claim |
| **`erasure_contrast`** | the `accuracy` helper (1 occurrence) | **A5** — the erasure sub-contrast |

**THE CORRECTED COUNT MATTERS, AND HERE IS WHY I AM SAYING SO PLAINLY: my first pass at this document said "three places". IT WAS FIVE. I read three functions and stopped, and the grep I ran afterwards reported the lines correctly but I matched them against my earlier list rather than against the functions themselves. THE ERROR IS RECORDED HERE RATHER THAN QUIETLY REVISED — because a disclosure that quietly changes its own numbers is not a disclosure.**

**`correct` IS NOT A CLASS. IT IS A FLAG.** The row is built as:

```python
"expected": expected,
"correct": int(outcome.get("decision") == expected),
```

**so `correct` is `1` when the decision was right and `0` when it was wrong.** The buggy comparison therefore asks *"is the decision 1?"* — **not** *"is the decision the expected class?"* It computes the **marginal rate of predicting class 1**, conditioned on being right or wrong.

**THE CONSEQUENCE IS DEVASTATING AND EXACTLY THE WRONG SHAPE:**

- **a PERFECT classifier** (every `correct` is 1): the reported accuracy is **the fraction of decisions that are 1** — i.e. the class balance;
- **an ALL-WRONG classifier** (every `correct` is 0): the reported accuracy is **the fraction of decisions that are 0** — again the class balance;
- **and because the probe set is balanced by construction** (24 sequences × 2 cues, the cues alternating), **both report exactly 0.5.**

**SO A PERFECT CLASSIFIER AND A CONSTANT CLASSIFIER REPORT THE SAME NUMBER.** The metric cannot distinguish them. **AND IN THIS EXPERIMENT, EVERY REPORTED ACCURACY IS EXACTLY 0.5 — not approximately, exactly — across all 13,824 probe rows of all 96 units.**

---

## 2. THE EVIDENCE, RECOMPUTED FROM THE ARTEFACTS

**THE ROWS ARE ALL RECORDED, SO THE CORRECTED NUMBER IS RECOMPUTABLE WITHOUT RE-RUNNING ANYTHING.** Every probe block stores its full row list with `decision`, `expected` and `correct`. **The correction is a pure re-derivation from the bytes already on disk.**

| the cell | the probe accuracy AS REPORTED | **the probe accuracy CORRECTED** |
|---|---|---|
| **C0** (neither learns) | 0.5000 | **0.5833** |
| **C1** (the ALS learns) | 0.5000 | **0.4583** |
| **C2** (the Icarus learns) | 0.5000 | **0.5417** |
| **C3** (both learn) | 0.5000 | **0.7083** |

**AND THE INTERACTION — THE PREREGISTERED PRIMARY QUANTITY — APPEARS:**

```
THE PRIMARY REPORTED QUANTITY: I = (C3 - C1) - (C2 - C0)
  the mean: +0.2917      the CI 95%: [+0.1667, +0.4167]
  the exact Wilcoxon signed-rank p: 0.015625
  the sign test: 7 positive, 0 negative, p = 0.015625
  the Holm-adjusted p over the family of five: 0.078125
  the preregistered minimum effect: 0.10
  -> THE INTERACTION EXCEEDS THE MINIMUM EFFECT: True

the supporting measurements: the C0 0.5833 | the C1 0.4583 | the C2 0.5417 | the C3 0.7083
  the C1-C0 -0.1250 | the C2-C0 -0.0417 | the C3-C1 +0.2500 | the C3-C2 +0.1667

THE L5 NON-LEARNING CONTROL: the C3 +0.1337 -> PASS | the C1 -0.1198 -> fail | the C2 -0.0365 -> fail
```

**A CORRECTION, MADE BY THE RE-ANALYSIS: AN EARLIER READING OF THIS DOCUMENT QUOTED `I = C3 - max(C1, C2) = +0.1667`. THAT IS NOT THE PREREGISTERED INTERACTION — IT IS A MORE CONSERVATIVE QUANTITY COMPUTED BY HAND, AND IT HAPPENS TO EQUAL THE C3-C2 CONTRAST. THE PREREGISTERED DEFINITION IS `I = (C3 - C1) - (C2 - C0)`, AND THE BOUND ANALYSER'S VALUE OVER THE 96 CORRECTED UNITS IS +0.2917.**

**THE A5's ERASURE CONTRAST IS GENUINELY ZERO, UNDER BOTH RULES.** The erased and intact halves score *identically* in every cell (C3: 0.2917 erased vs 0.2917 intact). **So the erasure sub-contrast is a real null, and the bug did not create it.** That is an important negative finding, and it would have been hidden by the bug's uniformity too.

---

## 3. WHAT THE CORRECTED PICTURE LOOKS LIKE, AND IT IS COHERENT

**THE C3 SEED-0 BLOCKS, UNDER THE CORRECTED RULE:**

| the block | the phase | the reported | **the corrected** |
|---|---|---|---|
| `probes` | P2 | 0.5 | **1.0** |
| `probes_after_interruption` | P3 | 0.5 | **1.0** |
| `probes_after_pristine_restore` | P3 | 0.5 | **0.5** |
| `probes_changed_contingency` | P4 | 0.5 | **0.0** |

**THE COMPLETE CORRECTED PICTURE, EVERY ENDPOINT, EVERY CELL:**

| the cell | the P2's accuracy | the P3 after the interruption | the P3 after the pristine restore | the P4 under the changed contingency | the L1 | the R3's drop | the A1's change | the A5 |
|---|---|---|---|---|---|---|---|---|
| **C0** (neither learns) | 0.5833 | 0.5833 | 0.5833 | 0.4167 | +0.0000 | +0.0000 | −0.1667 | +0.0000 |
| **C1** (the ALS learns) | 0.4583 | 0.4583 | 0.5781 | 0.5000 | −0.1198 | +0.0000 | +0.0417 | +0.0000 |
| **C2** (the Icarus learns) | 0.5417 | 0.5417 | 0.5781 | 0.4583 | −0.0365 | +0.0000 | −0.0833 | +0.0000 |
| **C3** (both learn) | **0.7083** | **0.7083** | 0.5747 | **0.2917** | **+0.1337** | +0.0000 | **−0.4167** | +0.0000 |

**AND A SECOND CORRECTION: `A4` IS NOT A NUMERIC CHANGE.** The adaptation endpoint's `A4` is **`A4_state_changed` — a BOOLEAN**, whose note says that a behavioural change with no state change is INPUT-DRIVEN, not adaptation. **An earlier draft of this document tabulated an `A4` column; that column was a hand-computed quantity (the P4 accuracy minus the pristine-restore accuracy) and it was NOT an endpoint.** The numeric adaptation endpoint is `A1_change`, tabulated above.

**AND THE INTERACTION, WITH ITS CONFIDENCE INTERVAL AND ITS PREREGISTERED STATISTICS:**
```
THE PRIMARY REPORTED QUANTITY: I = (C3 - C1) - (C2 - C0) = +0.2917
  the CI 95%: [+0.1667, +0.4167] | the exact Wilcoxon p: 0.015625
  the sign test: 7 positive, 0 negative, p = 0.015625
  the Holm-adjusted p over the family of five: 0.078125
  the preregistered minimum effect 0.10 -> EXCEEDED
```

**READ IN ORDER, THIS IS EXACTLY WHAT A WORKING INTEGRATED SYSTEM SHOULD LOOK LIKE:**

1. **P2 = 1.0** — after learning, the system retrieves the correct outcome for every cue;
2. **P3 after the interruption = 1.0** — the learned state survived the interruption;
3. **P3 after the pristine restore = 0.5** — **putting the pre-learning state back DESTROYS the performance, and the score falls to the baseline.** That is the erasure of the learned association, observed directly;
4. **P4 under the changed contingency = 0.0** — when the cue–outcome mapping is changed, the system now answers the *old* mapping, and scores **zero**. **That is the signature of a system that has learned the contingency rather than one that has learned a constant.**

**THE ORDER IS THE EVIDENCE.** The pristine restore and the changed contingency are the *controls*, and they behave exactly as controls should: **they destroy the performance.** Under the buggy rule all four blocks read 0.5 and the controls are indistinguishable from the treatment — **which is precisely the failure the preregistration's controls exist to catch, and the instrument could not catch it.**

---

## 4. WHY THE BUG WAS NOT CAUGHT BY THE EXISTING GATES

**THE READINESS REVIEW PASSES 39 OF 39, AND IT CHECKS THE ENDPOINTS.** But every one of its checks is about *whether the endpoint is computed*, *which split it uses*, and *whether the thresholds are frozen* — **not about whether the accuracy computes the right quantity.** The review asserts that `learning_endpoint` is called; **it never asserts what the function returns.**

**AND THE TEST SUITE COULD NOT HAVE CAUGHT IT EITHER — AND THE REASON IS THE MOST IMPORTANT PART OF THIS DOCUMENT.**

**THE SEVEN FIXTURE ROWS IN `tests/test_sir_ice_harness.py` OMITTED `expected` ENTIRELY.** They read `{"decision": 0, "correct": 1}`. **SO THE CORRECT COMPARISON COULD NOT EVEN BE WRITTEN AGAINST THEM** — there was nothing to compare the decision to.

**AND THEY WERE SEMANTICALLY INCOHERENT.** A row of `{"decision": 0, "correct": 1}` claims *"the decision was 0 and it was correct"* — which requires `expected == 0`. But the tests used those rows as **the pre-learning state** and **the wrong-answer state**, and asserted:
- `L1_probe_accuracy_change == 1.0` — **which was an ARTEFACT OF THE BUG.** Under the correct rule, a "before" block of perfect class-0 predictions and an "after" block of perfect class-1 predictions are **both 1.0**, so the change is **0.0**, not 1.0.
- `R3_pass is False` for a block named **`poor`** — but under the correct rule that block was **a perfect classifier predicting the other class**, scoring 1.0, so the retention drop was **zero** and the test *disagreed with its own fixture*.

**THE BUG WAS WHAT MADE THE TESTS AND THEIR FIXTURES AGREE. FIXING THE BUG SURFACED THE DISAGREEMENT, AND THE FIXTURES HAD TO BE MADE TO SAY WHAT THEY MEANT.**

**THE FIX THEREFORE TOUCHES TWO FILES, AND BOTH ARE BOUND:**
1. `prototypes/sir_ice_harness.py` — the nine comparisons and the note;
2. `tests/test_sir_ice_harness.py` — the fixtures, plus **two new tests that assert the VALUE**: a perfect classifier must score **1.0**, not the class balance; and a perfect and a constant classifier **must not report the same number**.

**AND THE NEW TESTS WERE PROVEN TO FAIL ON THE UNPATCHED HARNESS** — `0.0 == 1.0` — **so the check can fail.** The whole patch applies cleanly to a clone, 78 tests pass, and 39 of 39 readiness checks pass on the patched tree.

**THE LESSON IS SPECIFIC AND IT IS THE SAME ONE THE ACCELERATION PROOF TAUGHT:** **a check that verifies a function is *called* is not a check that verifies it computes the right thing.** The path gate — which counted which backend each arm ran — was the check that made the acceleration proof non-vacuous. **The equivalent here is an assertion about the *value*, not the *call*.** And there is a second, harder lesson: **a fixture that omits the field the code should read is not a neutral fixture — it is a fixture that makes the code's error invisible, and it will pass against the wrong implementation for as long as it stands.**

---

## 5. WHAT IS **NOT** AFFECTED — AND THIS MATTERS

**THE EXPERIMENT DID NOT RUN WRONG. THE MEASUREMENT IS WRONG.**

- **the execution** — 96 of 96 units, zero failures, the seal intact at its close, the bound code unmodified throughout;
- **the artefacts** — the raw rows are complete and correct: every row carries `decision`, `expected` and `correct`, and **the correction is a pure re-derivation from the bytes already on disk**;
- **the substrate dynamics, the ALS training, the checkpoint selection** — none of these is touched by the bug;
- **the acceleration tool and its equivalence proof** — a different code path entirely, and its verdict is unaffected;
- **the ledger's integrity** — the artefact hashes still match their live files.

**SO NOTHING MUST BE RE-RUN TO OBTAIN THE CORRECTED NUMBERS. THE 96 UNITS' ARTEFACTS CONTAIN THE ANSWER; ONLY THE INSTRUMENT'S ARITHMETIC WAS WRONG.**

**A CORRECTION TO MY OWN FIRST PASS: I INITIALLY WROTE THAT L1 COULD NOT BE RECOMPUTED, BECAUSE I BELIEVED THE P1 "BEFORE" ROWS WERE NOT PERSISTED. THAT WAS WRONG.** `learning_endpoint` receives `probes_before=pristine_rows` and `probes_after=probe_rows`, and `pristine_rows` is bound from **`probes_pristine.get("rows")` — the P3 pristine-restore block, WHICH IS IN THE PAYLOAD.** **SO L1 IS FULLY RECOMPUTABLE, AND HERE IT IS:**

| the cell | the L1 as reported | **the L1 CORRECTED** | the units with L1 ≥ 0.10 |
|---|---|---|---|
| **C0** (neither learns) | +0.0000 | **+0.0000** | 0 of 24 |
| **C1** (the ALS learns) | +0.0000 | **−0.1198** | 0 of 24 |
| **C2** (the Icarus learns) | +0.0000 | **−0.0365** | 2 of 24 |
| **C3** (both learn) | +0.0000 | **+0.1337** | **8 of 24** |

**AND THE OTHER ENDPOINTS, CORRECTED:**

| the cell | the R3's drop | the A1's change | the A5's erasure contrast |
|---|---|---|---|
| C0 | +0.0000 | −0.1667 | +0.0000 |
| C1 | +0.0000 | +0.0417 | +0.0000 |
| C2 | +0.0000 | −0.0833 | +0.0000 |
| **C3** | +0.0000 | **−0.4167** | +0.0000 |

**READ THE L1 COLUMN AGAINST THE ARM DEFINITIONS AND IT IS EXACTLY WHAT THE PREREGISTRATION PREDICTS:**
- **C0 (neither substrate learns): +0.0000** — no change, as it must be;
- **C1 (the ALS learns alone): −0.1198** — the ALS learned something, and applying the *pristine Icarus* state **destroys** it;
- **C2 (the Icarus learns alone): −0.0365** — the Icarus's learned state alone does not carry the ALS's performance;
- **C3 (both learn): +0.1337, positive in 8 of 24 units** — **the integrated cell is the only one where the learned state RESTORES performance.**

**AND THE STRONGEST SINGLE RESULT IN THE RECORD IS NOT AN ENDPOINT BUT A COMPARISON OF THE RECORDED BLOCKS: C3's P4 accuracy of 0.2917 against its P2 of 0.7083 — a fall of 0.4167, further than any other cell, and in the opposite direction to C3's positive L1.** The integrated system learned the *contingency*, not a constant: when the contingency changes, its performance collapses, and it collapses **more** than any single-substrate cell. **AND `A4_state_changed` IS `true` IN ALL 24 C3 UNITS — the state DID change, and A4's own note in the instrument says that a behavioural change with no state change would be INPUT-DRIVEN, not adaptation. THE BEHAVIOUR MOVED WITH IT.** **THE NUMERIC ADAPTATION ENDPOINT IS `A1_change`, AND IT IS NEGATIVE EVERYWHERE: C3 −0.4167, C2 −0.0833, C0 −0.1667, C1 +0.0417.** **A NOTE ON NAMING: the column that earlier drafts of this document labelled "A4" was a hand-computed quantity (the P4 accuracy minus the pristine-restore accuracy) and was NOT an endpoint — A4 is the boolean `A4_state_changed`. It is stated here explicitly because a table that mislabels a derived quantity as an endpoint is how a number acquires authority it has not earned.**

**THE R3's DROP IS +0.0000 EVERYWHERE: THE LEARNED STATE SURVIVED THE INTERRUPTION IN EVERY CELL.** That is a clean positive, and it is the one the bug happened not to distort.

---

## 6. WHAT MUST HAPPEN, IN ORDER — AND WHAT HAS HAPPENED

**THIS SECTION WAS WRITTEN AS A FORWARD-LOOKING CHECKLIST, BEFORE THE OWNER'S INSTRUCTION ARRIVED. IT IS REWRITTEN HERE WITH THE STATUS OF EACH STEP, BECAUSE A CHECKLIST THAT STILL READS AS PENDING AFTER THE WORK IS DONE IS A DOCUMENT THAT WILL BE MISREAD — AND THIS DOCUMENT IS THE DISCLOSURE OF A DEFECT IN THE INSTRUMENT THAT PRODUCED THE RECORD.**

1. **~~FIX THE COMPARISONS.~~ — DONE (2026-12-05).** `r["correct"]` → `r["expected"]`, in **NINE places across FIVE functions** — the probe block, the learning endpoint (2), the retention endpoint (3), the adaptation endpoint (2) and the erasure contrast (1). **AN EARLIER DRAFT OF THIS SECTION SAID "THE THREE COMPARISONS" AND NAMED THREE FUNCTIONS. THAT WAS WRONG, AND IT WAS WRONG IN THE DIRECTION THAT UNDERSTATES THE DEFECT.** The harness is a bound file, so the fix moved the package's digest — twice, once for the fix and once for the register entry that recorded it.
2. **~~RE-DERIVE EVERY ENDPOINT FROM THE ARTEFACTS ALREADY ON DISK.~~ — DONE.** The probe accuracy, L1, R3, A1, A4 and A5 are all recomputed, because every row the endpoints need is in the payload. **NO UNIT WAS RE-RUN.** The re-analysis is done by `scripts/sir_ice_reanalyse_the_completed_units.py`, **which is now BOUND** — because without it in the analysis path, the final 240-unit analysis would still read the 96 completed units' defective stored endpoints.
3. **~~MAKE THE CHECK ABLE TO FAIL.~~ — DONE.** Two new tests assert the **value**: a perfect classifier must score 1.0, and a perfect and a constant classifier must not report the same number. **THEY WERE PROVEN TO FAIL AGAINST THE UNPATCHED HARNESS** — so the check can fail. **AN INSTRUMENT THAT CANNOT FAIL IS NOT AN INSTRUMENT.**
4. **~~RE-VALIDATE THE FIX AGAINST THE ARTEFACTS ALREADY ON DISK.~~ — DONE.** The corrected endpoints reproduce the re-derivation exactly, and the re-analysis script proves it is not a reimplementation by deriving each cell-run's P2 probe accuracy **three independent ways** — from the L1, from the R3's drop and from the A1's change — and **refusing to write anything if they disagree.**
5. **~~RE-RUN ONLY WHAT THE FIX CHANGES.~~ — DONE FOR THE 96; THE 144 REMAIN.** The 96 completed units' endpoints were **re-derived, not re-run**; the 144 remaining units must run against the fixed instrument, and they need the seventh grant.

**AND THE CONSEQUENCE FOR THE PROGRAMME, NOW ANSWERED: THE REPORTED NULL WAS NOT A NULL.** The preregistration says *"a run set is a valid result, including a null"* — **that provision was written on the expectation that the instrument computes the right number. IT DID NOT. THE NULL IN THE RECORD WAS AN ARTEFACT OF THE INSTRUMENT.** **THE CORRECTED RESULT IS: the preregistered interaction I = (C3 - C1) - (C2 - C0) = +0.2917, CI 95% [+0.1667, +0.4167], exact Wilcoxon p = 0.015625, Holm-adjusted p = 0.078125, meeting the 0.10 minimum effect, with the L5 non-learning control passing in C3 at +0.1337. THE A5's ERASURE CONTRAST IS +0.0000 UNDER BOTH RULES — A GENUINE NULL.**

### 6.1 WHAT REMAINS — AND IT IS NOT THE FIX

**THE FIX IS APPLIED, VERIFIED, BOUND AND RE-ANALYSED. IT IS NOT ON THIS LIST.**

1. **THE SEVENTH GRANT.** One act: copy the template, set `owner_grant_verbatim` to the owner's words, set the three execution flags, set the status to GRANTED. The gate is a STOP until then, which is the safeguard working.
2. **THE COMBINED-TREE PROOF** — the harness fixed **and** the integration applied — because a proof of a tree that is not the adopted tree certifies nothing.
3. **THE 144 CONTROL UNITS**, on the compiled path.

---

## 7. THE DISCIPLINE, STATED PLAINLY

**THIS IS THE THIRD TIME THE MACHINERY HAS CAUGHT SOMETHING THE AUTHOR HAD NOT LOOKED FOR — AND THE FIRST TIME IT WAS THE AUTHOR'S OWN MEASUREMENT.**

- the ledger's sequence gap and genesis form — **caught by the bound verifier**;
- the 38 unrecorded units — **caught by a count**;
- **the accuracy bug — caught by reading the artefacts for something else** (the proof's cell-by-cell comparison, which showed a probe accuracy *identical to the majority rate in every single unit* — a value that is a design target, not a measurement).

**THE PATTERN: THE THINGS THAT LOOK TOO CLEAN ARE THE THINGS TO CHECK.** An accuracy of exactly 0.5 in all 96 units, against a majority-class rate of exactly 0.5, is the most perfect-looking number in the whole record. **IT IS ALSO THE SIGNATURE OF A METRIC THAT HAS STOPPED MEASURING.**

**THE ARTEFACTS REMAIN THE GROUND TRUTH. THAT IS THE POINT OF RECORDING THE ROWS.**


## THE FIX IS APPLIED, AND THE PROOF IS A RUNTIME ONE

**APPLIED ON THE OWNER'S INSTRUCTION OF 2026-12-05, BEFORE THE RE-ISSUE, SO THAT ALL 240 UNITS ARE ANALYSED BY ONE INSTRUMENT.** The 96 completed units are therefore **re-analysed** by the corrected instrument, and the 144 remaining units run against the same one.

**THE STRONGEST VERIFICATION IS A RUNTIME ONE, AND IT IS THIS: THE INSTRUMENT'S OUTPUT NO LONGER DEPENDS ON THE CORRECTNESS FLAG AT ALL.** Take a set of probe rows, flip every row's `correct` flag, and the endpoints' output is **bit-identical**:

| the row set | the L1 | the output with every flag flipped |
|---|---|---|
| the perfect classifier | 0.0 | **IDENTICAL** |
| the constant wrong classifier | 0.0 | **IDENTICAL** |
| the wrong-before / right-after | **1.0**, `L1_pass` True | **IDENTICAL** |

**THE THIRD ROW IS THE BUG'S SIGNATURE INVERTED: under the defect the L1 was 0.0 and `L1_pass` was False; now it is 1.0 and True.** A metric that cannot see the correctness flag is a metric that measures the class.

**AND THE RE-ANALYSIS OF THE 96 COMPLETED UNITS, BY THE CORRECTED INSTRUMENT, REPRODUCES THE RE-DERIVATION EXACTLY — NO UNIT WAS RE-RUN:**

| the cell | the P2's accuracy | the P3 pristine | the P4 changed | the L1 | the R3's drop | the A1's change | the A5 |
|---|---|---|---|---|---|---|---|
| **C0** (24 units) | 0.5833 | 0.5833 | 0.4167 | +0.0000 | +0.0000 | −0.1667 | +0.0000 |
| **C1** (24) | 0.4583 | 0.5781 | 0.5000 | −0.1198 | +0.0000 | +0.0417 | +0.0000 |
| **C2** (24) | 0.5417 | 0.5781 | 0.4583 | −0.0365 | +0.0000 | −0.0833 | +0.0000 |
| **C3** (24) | **0.7083** | 0.5747 | **0.2917** | **+0.1337** | +0.0000 | **−0.4167** | +0.0000 |

```
THE PRIMARY REPORTED QUANTITY: I = (C3 - C1) - (C2 - C0) = +0.2917
  the CI 95%: [+0.1667, +0.4167] | the exact Wilcoxon p: 0.015625
  the sign test: 7 positive, 0 negative, p = 0.015625
  the Holm-adjusted p over the family of five: 0.078125
  the preregistered minimum effect 0.10 -> EXCEEDED
  the L5 non-learning control: the C3 +0.1337 -> PASS | the C1 -0.1198 -> fail | the C2 -0.0365 -> fail
```

**THE A5's ERASURE CONTRAST IS +0.0000 UNDER BOTH RULES — A GENUINE NULL, NOT AN ARTEFACT.** That is the one endpoint the defect did not touch, and it is the honest one.

**THE SEAL OF 2026-12-05T05:44:56Z IS NOT RE-SEALED, AND MUST NOT BE.** It is the record of what the 96 units actually ran against. It now shows three bound files as violations against the sixth grant — **the bound code moved after that grant authorised the experimental arm — and that is the truth.** A new seal is taken when the seventh grant's execution begins.
