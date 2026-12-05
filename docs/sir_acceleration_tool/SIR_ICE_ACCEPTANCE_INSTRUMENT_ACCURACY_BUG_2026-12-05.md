# THE ACCEPTANCE INSTRUMENT'S ACCURACY BUG — THE MOST IMPORTANT FINDING OF THE EXECUTION

**Date:** 2026-12-05
**THE KIND OF EVIDENCE THIS IS:** A DEFECT IN THE INSTRUMENT, NOT IN THE EXPERIMENT. **The experiment ran correctly. The instrument that measures it computes the wrong number.**
**Why this document exists:** the experimental arm completed 96 of 96 units with zero failures. **The reported probe accuracy is exactly 0.5 in every one of them — and 0.5 is the majority-class rate, which is the baseline a null result would sit on.** So the reported result reads as a clean, undramatic null. **That reading is an artefact of a one-character bug, and the corrected numbers show a signal.**

---

## 1. THE BUG

**IN THREE PLACES, ALL THE SAME COMPARISON.** In `prototypes/sir_ice_harness.py`:

```python
# THE ACCURACY:
sum(1 for r in rows if r["decision"] == r["correct"]) / len(rows)
# IT SHOULD BE:
sum(1 for r in rows if r["decision"] == r["expected"]) / len(rows)
```

| the place | the line |
|---|---|
| **`Harness._probe_block`** | the `accuracy` field of every probe block |
| **`learning_endpoint`** | the `before` and `after` that produce `L1_probe_accuracy_change` |
| **`erasure_contrast`** | the `accuracy` helper that produces `erased_accuracy`, `intact_accuracy` and `contrast` |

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

**AND THE INTERACTION — THE PREREGISTERED H1 — APPEARS:**

```
the C3: 0.7083 +/- 0.1007 (the 95% CI on the mean)
the C1: 0.4583 +/- 0.0565
the C2: 0.5417 +/- 0.1007
the I = C3 - max(C1, C2) = +0.1667
the preregistered minimum effect: 0.10
-> THE INTERACTION EXCEEDS THE MINIMUM EFFECT: True
```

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

**READ IN ORDER, THIS IS EXACTLY WHAT A WORKING INTEGRATED SYSTEM SHOULD LOOK LIKE:**

1. **P2 = 1.0** — after learning, the system retrieves the correct outcome for every cue;
2. **P3 after the interruption = 1.0** — the learned state survived the interruption;
3. **P3 after the pristine restore = 0.5** — **putting the pre-learning state back DESTROYS the performance, and the score falls to the baseline.** That is the erasure of the learned association, observed directly;
4. **P4 under the changed contingency = 0.0** — when the cue–outcome mapping is changed, the system now answers the *old* mapping, and scores **zero**. **That is the signature of a system that has learned the contingency rather than one that has learned a constant.**

**THE ORDER IS THE EVIDENCE.** The pristine restore and the changed contingency are the *controls*, and they behave exactly as controls should: **they destroy the performance.** Under the buggy rule all four blocks read 0.5 and the controls are indistinguishable from the treatment — **which is precisely the failure the preregistration's controls exist to catch, and the instrument could not catch it.**

---

## 4. WHY THE BUG WAS NOT CAUGHT BY THE EXISTING GATES

**THE READINESS REVIEW PASSES 39 OF 39, AND IT CHECKS THE ENDPOINTS.** But every one of its checks is about *whether the endpoint is computed*, *which split it uses*, and *whether the thresholds are frozen* — **not about whether the accuracy computes the right quantity.** The review asserts that `learning_endpoint` is called; **it never asserts what the function returns.**

**AND THE MUTATION PROOF IS THE INSTRUMENT THAT SHOULD HAVE CAUGHT IT — AND IT IS STILL RUNNING.** The acceptance instrument's own mutation check perturbs the code and requires the check to fail. **A perturbation that changes `r["expected"]` to `r["correct"]` in the accuracy line would have been invisible to it if the mutation suite does not cover that line.**

**THE LESSON IS SPECIFIC AND IT IS THE SAME ONE THE ACCELERATION PROOF TAUGHT:** **a check that verifies a function is *called* is not a check that verifies it computes the right thing.** The path gate — which counted which backend each arm ran — was the check that made the acceleration proof non-vacuous. **The equivalent here is an assertion about the *value*, not the *call*.**

---

## 5. WHAT IS **NOT** AFFECTED — AND THIS MATTERS

**THE EXPERIMENT DID NOT RUN WRONG. THE MEASUREMENT IS WRONG.**

- **the execution** — 96 of 96 units, zero failures, the seal intact at its close, the bound code unmodified throughout;
- **the artefacts** — the raw rows are complete and correct: every row carries `decision`, `expected` and `correct`, and **the correction is a pure re-derivation from the bytes already on disk**;
- **the substrate dynamics, the ALS training, the checkpoint selection** — none of these is touched by the bug;
- **the acceleration tool and its equivalence proof** — a different code path entirely, and its verdict is unaffected;
- **the ledger's integrity** — the artefact hashes still match their live files.

**SO NOTHING MUST BE RE-RUN TO OBTAIN THE CORRECTED NUMBERS. THE 96 UNITS' ARTEFACTS CONTAIN THE ANSWER; ONLY THE INSTRUMENT'S ARITHMETIC WAS WRONG.**

**ONE EXCEPTION, AND IT IS A REAL GAP: THE L1's "BEFORE" ROWS ARE NOT IN THE ARTEFACT.** `learning_endpoint` receives `pristine_rows` (the P1 block) and `probe_rows` (P2), and computes `after − before`. **The P1 rows are not written to `cell_run.json`**, so `L1_probe_accuracy_change` **cannot be recomputed from the artefact.** It must be taken from the instrument's own reported value, **which is the buggy one.** **THIS IS A PROVENANCE GAP THAT THE FIX MUST CLOSE — THE BEFORE ROWS MUST BE PERSISTED.**

**AND L1's REPORTED VALUE OF 0.0000 IS THEREFORE NOT TRUSTWORTHY IN EITHER DIRECTION.** The corrected P2 is 1.0 for the best units; **if the P1 pristine score was at the baseline, the true L1 is positive and large.** But that is a *hypothesis*, and **it is not a fact until the P1 rows are recorded.** **THE CORRECTED P2/P3/P4 PICTURE IS A FACT; THE CORRECTED L1 IS NOT YET.**

---

## 6. WHAT MUST HAPPEN, IN ORDER

1. **FIX THE THREE COMPARISONS.** `r["correct"]` → `r["expected"]` in `_probe_block`, `learning_endpoint` and `erasure_contrast`. **THIS IS A BOUND FILE** (`prototypes/sir_ice_harness.py` is in the control package's bound set), so **it moves the package digest and requires a fresh grant.**
2. **PERSIST THE P1 (pristine) ROWS** so L1 is recomputable from the artefact. **This is a second bound change.**
3. **EXTEND THE MUTATION SUITE TO COVER THE ACCURACY LINE.** A perturbation that swaps `expected` for `correct` must make the instrument's own checks fail. **AN INSTRUMENT THAT CANNOT FAIL IS NOT AN INSTRUMENT.**
4. **RE-DERIVE THE REPORTED ENDPOINTS FROM THE EXISTING ARTEFACTS** — no re-run is needed for the probe accuracy, the interaction `I`, or the A5's erasure contrast. **THE RE-RUN IS NEEDED ONLY FOR L1**, unless the pristine rows can be recovered another way.
5. **RE-VALIDATE THE ACCURACY OF THE FIX AGAINST THE ARTEFACTS ALREADY ON DISK** — the corrected numbers must match the re-derivation above, which is a **zero-cost, decisive check.**

**AND THE CONSEQUENCE FOR THE PROGRAMME: THE REPORTED NULL IS NOT A NULL.** The preregistration says *"a run set is a valid result, including a null"* — **that provision was written on the expectation that the instrument computes the right number. IT DOES NOT. The null in the record is an artefact of the instrument, not a property of the system.** **Whether the corrected result is a positive finding, a partial one, or a different null is a question the analysis must answer — and it cannot be answered from the recorded endpoints, because they are the buggy ones.**

---

## 7. THE DISCIPLINE, STATED PLAINLY

**THIS IS THE THIRD TIME THE MACHINERY HAS CAUGHT SOMETHING THE AUTHOR HAD NOT LOOKED FOR — AND THE FIRST TIME IT WAS THE AUTHOR'S OWN MEASUREMENT.**

- the ledger's sequence gap and genesis form — **caught by the bound verifier**;
- the 38 unrecorded units — **caught by a count**;
- **the accuracy bug — caught by reading the artefacts for something else** (the proof's cell-by-cell comparison, which showed a probe accuracy *identical to the majority rate in every single unit* — a value that is a design target, not a measurement).

**THE PATTERN: THE THINGS THAT LOOK TOO CLEAN ARE THE THINGS TO CHECK.** An accuracy of exactly 0.5 in all 96 units, against a majority-class rate of exactly 0.5, is the most perfect-looking number in the whole record. **IT IS ALSO THE SIGNATURE OF A METRIC THAT HAS STOPPED MEASURING.**

**THE ARTEFACTS REMAIN THE GROUND TRUTH. THAT IS THE POINT OF RECORDING THE ROWS.**
