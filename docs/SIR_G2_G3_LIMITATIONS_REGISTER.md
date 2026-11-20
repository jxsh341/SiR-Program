# ICA-G2/G3 — Limitations Register

**Status:** **DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION.**
**Purpose:** identify what even successful results would **not** establish.
**Date:** 2026-11-16

**Standing preference applied:** *every result states its verification level; NOT-TESTED items appear as first-class rows; and a plain paragraph names what has not been vigorously checked.*

---

## 1. Why this register exists

The V5/V5.1 sequence produced two independent instances of the same failure: **the general claim was stronger than the specific claim, and the gap was invisible until it cost a protocol generation.** V5 validated six gates and failed to connect the components; V5.1's G7 validated the production pathway and still missed two defective arms.

This register is the preventive measure for the next cycle. **Each row names a claim that a reader might reasonably make after a clean G2/G3 result, and states why the result would not license it.**

---

## 2. Limitations of the G2 design itself

| ID | Limitation | Detail | What it forecloses |
|---|---|---|---|
| **GL-01** | **n=4 per cell is small** | Four reps estimate a rate with wide CIs. **A wider interval than the observed difference is a real possibility** | Cannot resolve small differences between cells; cannot claim tight bounds on reliability; a null at n=4 is **not** evidence of impossibility |
| **GL-02** | **Partial crossing by design** | Candidate definition is `n/a` for cues without a characterised group; drive configuration is not available for every cue | **Between-cue comparisons are not clean** — a cue's outcome cannot be attributed to one factor where others vary. The preregistration must state the exact cell list and the partial-crossing rationale **before** any run |
| **GL-03** | **Dose ceiling of 80 trials** | Deliberate. The owner directed that dose escalation is a hypothesis, not a design premise | A cue that would acquire at 200 trials would be recorded as failing. **This is a bounded statement about the regime, not a statement about the substrate's ceiling** — and must be worded that way in every downstream document |
| **GL-04** | **No stimulus broadening** | Cue rate fixed at 200 Hz, probe at 1000 ms, hard guard at 150,000 spikes/trial | Cannot explore whether a different drive configuration outside the frozen envelope changes acquisition. **The guard fired at 163,356 in the recorded full-drive attempt — this is a hard constraint, not a caution** |
| **GL-05** | **One plasticity rule, one eta** | `FROZEN_PLASTICITY`, `eta = 1e-4`, content-hash pinned | Cannot distinguish "this cue cannot learn" from "this cue cannot learn *at this eta*". **A substrate-level claim requires a rule or eta arm — out of scope here** |
| **GL-06** | **One snapshot** | `run-007`, pristine hash `384406e9278ae0c0` | No claim about robustness to snapshot, closure, or pruning variation |
| **GL-07** | **No mechanism arms** | G2 is an observational factor design — no ablation, no lesion, no rule variant | **Causal mechanism claims are unavailable.** A factor that correlates with acquisition is not a cause. The §2.6 interpretation order narrows explanations but does not establish one |
| **GL-08** | **Reproduction gate is binary** | If an incumbent cell fails to reproduce, the protocol stops | The stop is deliberate and correct, but it means a single non-reproduction blocks all treatment interpretation |
| **GL-09** | **Cue-alone retrieval is the only retrieval endpoint** | No multi-association interference probe, no partial-cue probe | Cannot distinguish "retrieved the right association" from "retrieved something at all" beyond the wrong-cue control |
| **GL-10** | **The five controls are per-rep, not per-cell** | A control failure invalidates the rep, not the whole cell | A cell can survive with fewer valid reps than planned — **the CI widens accordingly, and the verdict must show the valid n, not the planned n** |

---

## 3. Limitations of the G3 design itself

| ID | Limitation | Detail | What it forecloses |
|---|---|---|---|
| **GL-11** | **The validation set is small** | n ≈ 4–8 cues | Cannot support a claim of general predictive power; **the CIs on held-out accuracy will be wide and must be quoted** |
| **GL-12** | **Predictive correlation is not mechanism** | P-1…P-10 are structural correlations | **No causal claim** about why a cue acquires. Mechanism claims need ablation/route-lesion arms, which G3 does not include |
| **GL-13** | **The validation population is the screened population** | Structural screening precedes validation by necessity | The predictor's scope is **bounded by the screen's selectivity** — which V5 forces to be reported, and which is why `BOUNDED-BY-SCREEN` is a distinct verdict |
| **GL-14** | **The incumbent predictor is not directly comparable** | `p1a_dev` predicted **unlearnability**; G3 predicts learnability | **G3 does not overturn P1's 4/6 result — it asks a different question properly.** Any document comparing the two must state this explicitly |
| **GL-15** | **DEV is only four cues** | Thresholds are fitted on a very small development set | A DEV-fitted threshold may be unstable. **V3 (threshold transferred unchanged) tests transfer, not threshold optimality** — a predictor may transfer but be poorly tuned, and that is a result, not a defect |
| **GL-16** | **`PREDICTIVE-INCONCLUSIVE` is a real possibility** | If VAL lacks an outcome class, discrimination is untested | The protocol may return a design verdict rather than a scientific one. **This is the fail-closed behaviour working as intended** — and it must not be quietly re-run with a new VAL set until a class appears, which would be a scope change requiring its own registration |
| **GL-17** | **The expected-fail class is defined from the DEV pattern** | "Expected to fail" is inferred from four known cues plus structural screening | If that inference is wrong, VAL may contain fewer hard cases than designed. **The outcome-class composition check (E7.7) catches this** — and it is why that check is mandatory |

---

## 4. What a clean G2/G3 result still would NOT establish

**This is the section the owner asked for: "what even successful results would not establish."**

| ID | Claim a reader might make | Why it is **not** licensed | What would be needed |
|---|---|---|---|
| **GL-18** | "Icarus is a general learner" | A characterised cue set that acquires is **not** generality. P1's negative predictor result is a measured boundary, not a solved problem | A predictor over an unrestricted cue population, or a much larger acquisition survey |
| **GL-19** | "The acquisition regime is predictable" | Only if G3 returns `PREDICTIVE`. **`NOT-PREDICTIVE (BOUNDED)` is a different and equally valid result** | G3's held-out result, whatever it is |
| **GL-20** | "Icarus can support the SiR task" | G2/G3 are **substrate-only**. The task needs 7 distinct cells; the protocol addresses 4 cues | **ICA-G4, ICA-G5, then ICA-G8** — a real-Icarus task-level arm |
| **GL-21** | "Icarus represents locations" | The location→cue binding is **caller-side metadata**. The substrate's single readout signals "retrieved/not", not "which location" | **A population-coded readout (ICA-G4)**, or a Level 2 claim scoped to exclude the dependency |
| **GL-22** | "Icarus remembers across episodes" | Per-call stateless by design; cross-execution persistence absent | **ICA-G7** — an architectural ruling plus, possibly, a substrate capability |
| **GL-23** | "The integration works with two substrates" | Nothing in G2/G3 touches the coordinator, the ALS, or the trust question | **ICA-G8 + Workstream 2** |
| **GL-24** | "SiR is a unified cognitive prototype" | **Level 2 requires five bar items; G2/G3 address one.** And the standing condition is *independently reviewed and separately authorized* evidence | **All of Workstream 1, plus Workstreams 2–4** |
| **GL-25** | "M1 is qualified" | M1 is a separate milestone with separate criteria. **M1 acceptance ≠ Level 2** | M1's own acceptance criteria, met and independently reviewed |
| **GL-26** | "Icarus can reverse or unlearn flexibly" | Reversal is **measured negative** (potentiative-only weights) and is not addressed by G2/G3 | A dedicated reversal capability — a separate workstream |
| **GL-27** | "Acquisition failure is understood mechanistically" | GL-07: observational design, no ablation. The §2.6 order narrows explanations; it does not establish one | Ablation / route-lesion / rule-variant arms |
| **GL-28** | "The negative predictor result has been overturned" | GL-14: it was about unlearnability. **G3 asks a different question** | Nothing — the two are simply different questions, and both stand |
| **GL-29** | "The n=8 result is confirmed" | It is **secondary evidence**: raw JSONs unrecoverable, authorization disputed, deliberately not promoted to `main`. **Nothing in G2/G3 changes that, and no G2/G3 result may be merged with it** | A fresh confirmatory run under the G2 protocol, separately authorized |
| **GL-30** | "The trust question is addressed" | It is not. `confidence` is recorded and ignored, per the standing rule | **Workstream 2** |

---

## 5. Items NOT TESTED — first-class rows

**Per the standing verification-status format: NOT-TESTED items appear as first-class rows, not as a footnote.**

| Item | Verification status | Note |
|---|---|---|
| Dose sufficiency above 80 trials | **NOT TESTED** | Deliberate ceiling (GL-03) |
| Acquisition under any eta ≠ 1e-4 | **NOT TESTED** | Frozen rule (GL-05) |
| Acquisition under any drive configuration outside the frozen envelope | **NOT TESTED** | Guard ceiling (GL-04) |
| Acquisition on a snapshot other than run-007 | **NOT TESTED** | (GL-06) |
| Causal mechanism of acquisition failure | **NOT TESTED** | (GL-07) |
| Cross-snapshot / cross-closure robustness | **NOT TESTED** | — |
| Multi-association interference during acquisition | **NOT TESTED** | (GL-09) |
| Population-coded readout | **NOT TESTED — and NOT PLANNED in G2/G3** | ICA-G4, structural substrate change |
| Cross-execution persistence | **NOT TESTED** | ICA-G7, architectural decision |
| General reasoning / compositional retrieval | **NOT TESTED** | Does not exist in this substrate |
| Reversal learning | **MEASURED NEGATIVE** | Not merely untested |
| Trust arbitration | **NOT TESTED** | Workstream 2 |
| Real-Icarus task-level contribution | **NOT TESTED** | ICA-G8, downstream |
| Level 2 bar items other than replicated acquisition | **NOT TESTED** | Workstreams 2–4 |

---

## 6. Plain paragraph — what has not been vigorously checked

**Nothing in G2/G3 has been executed.** No harness was written, no seed was drawn or accessed, no run was performed, no freeze was created, and no authorization record exists. The designs are **reasoned from measured evidence already on disk** — re-derived from `results/phase7b/P1_VERDICT.json`, `results/ica_m1/{association,separability}.json`, `results/phase7e1/E1_VERDICT.json`, `docs/ICA_M1_PREREG.md`, `docs/ICA_M1_LOCATION_ENCODING_AUDIT.md`, `scripts/phase7b_analysis.py`, `scripts/phase2_pool_prefilter.py` and `fly/api.py` — but **no design element has been tested by execution, and no threshold, sample size, criterion or verdict logic has been exercised against real or synthetic data.** The verdict logic in the analysis plan is **specified, not implemented**, and its branches are untested until the frozen analysis script exists and its synthetic tests run. **The candidate-definition hypothesis (§0.3 of the G2 specification) is a hypothesis derived from comparing two source files, not a demonstrated mechanism**; it is the first thing G2 is designed to test, and it may be wrong.

---

## 7. Boundaries restated

**Not authorized and not performed by these designs:**

code modification · experimental execution · access to experimental seeds · a new freeze or authorization record · changes to Icarus `main` · any Hybrid integration experiment · promotion of historical n=8 evidence · any change to the learning rule, stability guard, retrieval threshold or drive configuration.

**The existing evidence and its limitations remain unchanged.** The V5.1 frozen package remains intact at 94/94 pins with `execution_authorized: false`. The collective analysis remains byte-identical as first reported. **M1 remains NOT QUALIFIED. SiR remains Level 1 — Experimental Integration.**
