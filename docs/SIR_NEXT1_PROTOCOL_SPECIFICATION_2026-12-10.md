# NEXT-1 — Channel-Attribution Protocol Specification

> **SUPERSEDED AS THE AUTHORITATIVE TEXT BY
> `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` (2026-12-11), WHICH IS THE
> EXECUTION-READY PREREGISTRATION. THIS SPECIFICATION IS RETAINED UNCHANGED AS
> THE DESIGN RECORD IT WAS: ITS REQUIREMENTS **F1–F7** ARE CARRIED FORWARD INTO
> THE PREREGISTRATION WITH THEIR INTENT PRESERVED AND THEIR ACCEPTANCE CRITERIA
> MADE EXPLICIT, AND ITS ACCEPTANCE CRITERIA, STATISTICAL PLAN AND EVIDENCE
> DISCIPLINE ARE THE PREREGISTRATION'S. **WHERE THE TWO DIFFER, THE
> PREREGISTRATION GOVERNS.** THE PROGRAMME STATUS IS
> `docs/SIR_PROGRAMME_STATUS_2026-12-11.md`.

**Status: DESIGN ONLY. NOT AUTHORIZED. NOT EXECUTED.** This document specifies the experiment that SiR-ICE could not answer. It creates no authorization, moves no bound digest, and changes no frozen artefact. Execution requires a new preregistration, a rebuilt package, independent review, a separate owner grant and a green audit checklist — the same chain SiR-ICE itself followed.

**Parent evidence:** `docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md` and `docs/SIR_BRANCH5_LEVEL2_EVIDENCE_GAP_ASSESSMENT_2026-12-10.md` (NEXT-1), both built on `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`. The parent experiment's position, for reference: the interaction was **I = +0.2899**, 95% CI **[+0.1632, +0.4149]**, exact Wilcoxon and sign-test p **0.015625**, **Holm-adjusted p 0.078125** (not family-wise significant); the corrected R3 gap was **+0.1337** with **8/24** C3 units passing; and C3 exceeded the exact test baseline in **5/12** seeds against a required **10/12**.

**Power basis:** `results/sir_next1_design/NEXT1_POWER_ANALYSIS.json`, produced by `scripts/sir_next1_power_analysis.py`.

## 1. The question

> **When the consumer's entire visible channel is ablated, the cue-identity shortcut is removed, and the ALS's own drive is stripped of label information, does the real substrate's learned state still contribute to performance?**

SiR-ICE could not answer this because two of its instruments could not support the answer:

- the `shuffled_response` arm permuted the cue/sugar/bitter columns but **left MN9_L intact**, and Amendment 2 §4.3 identifies MN9_L's presence as the only cue-specific substrate signal at the cue-only probe — so the arm did not ablate the decisive information, and it **outperformed C3 by +0.2500** rather than sitting at baseline;
- the harness's cue identity **perfectly predicted the label within every phase** (Amendment 2 §4.4: 510 sugar / 390 bitter in P1, 0 of 60 mapping reversals; 360 bitter / 540 sugar in P4, again 0 of 60 reversals), so an ALS could in principle learn the contingency from its own features — a confound the design detects rather than assumes away, but which NEXT-1 should be able to remove.

## 2. What NEXT-1 must fix, before any spend

| # | The defect | The required correction | Where it lands |
|---|---|---|---|
| **F1** | Primary contrasts computed from raw P2 accuracy, while Amendment 2 §5.1 defines each cell as the L1 change | The bound analyser computes the L1-based contrasts and the per-cell `seeds_above_baseline` counts; both are asserted against the corrected per-unit endpoints by the regression test | `prototypes/sir_ice_analyser.py` (`cell_scores`, `primary_contrasts`, the supporting-measurement block) |
| **F2** | The exact Wilcoxon enumerates 2ⁿ sign assignments, so n = 24 makes one final analysis call cost hundreds of millions of inner steps | Freeze the exact implementation **before** the run: either the reference enumeration with n ≤ 20, or the dynamic-programming exact test, which must be **proved equal on every vector it analyses** and on a fixed validation set | `prototypes/sir_ice_analyser.py` |
| **F3** | The content ablation left MN9_L intact | The ablation covers **every** column the consumer can read, including MN9_L, with the permutation defined over the full consumer-visible vector | `prototypes/sir_ice_harness.py` (`_apply_control_to_observation`) |
| **F4** | The delivery receipt recorded substrate rates **before** the channel was replaced, so it could not establish what ALS received | The receipt records the **delivered** values, post-substitution, for every arm, and the receipt is written where the channel is built | `prototypes/sir_ice_harness.py` (`_record_channel_receipt`, `_encode_preregistered_channel`) |
| **F5** | Cue identity perfectly predicted the label within a phase | An **identity-dissociation** condition in which the ALS-visible cue identity is decorrelated from the true cue, so only the substrate's channel carries cue-specific information | `prototypes/sir_ice_harness.py` (feature assembly) |
| **F6** | The ALS's own drive could in principle carry label information | An **outcome-blind drive** condition in which the drive is cue-matched but label-blind, so the drive cannot serve as a label proxy | `prototypes/sir_ice_harness.py` (drive assembly) |
| **F7** | **The executed artefacts record no substrate backend**, so it cannot be established which implementation each unit ran — the same class of defect as the `random_channel` receipt, and it leaves the acceleration's cost benefit on the campaign unverifiable from the evidence | Every unit records **which substrate implementation ran**, as a receipt, alongside the delivered-channel receipt | `prototypes/sir_ice_harness.py` (receipt assembly) |

**F1–F7 touch authorization-bound files, so each moves the package digest.** Under the programme's rule, a bound-file change is a **STOP** until the package is rebuilt, independently reviewed and granted. **None of these changes is made in this document.**

## 3. Design

### 3.1 Core matrix

The four learning cells are retained unchanged — C0 (neither learns), C1 (ALS only), C2 (Icarus only), C3 (both) — because they are what makes the interaction interpretable. **The seed count changes; the cell structure does not.**

- **Seeds:** **24**, with 2 restarts averaged per seed (see §5).
- **Units:** 4 cells × 24 seeds × 2 restarts = **192 primary units**, plus the arm set below.
- **Everything else is inherited unchanged** from SiR-ICE: 60 sequences per seed, the 24/12/24 split, 15 acquisition episodes per sequence per phase, 2 probe trials per sequence, G = 15 unstimulated trials (300 ms), the same substrate checkpoints and the same exposure ledger. **NEXT-1 is a different experiment, not a re-analysis of SiR-ICE.**

### 3.2 Arms

Each arm is run on C3, matched to the same seed and restart, with identical exposure.

| Arm | Intervention | What it must show | Status in SiR-ICE |
|---|---|---|---|
| `intact` | none | the reference condition | C3 itself |
| `full_content_shuffle` | the **entire** consumer-visible channel, MN9_L included, is permuted across columns with its amount of activity preserved | **must sit at baseline**; a non-baseline arm is a declared failure of the control, not a discovery | new; replaces the incomplete `shuffled_response` |
| `scale_matched_noise` | channel values are replaced by scale-matched noise | must sit at baseline; the receipt must show the delivered values | extends `random_channel` with a corrected receipt |
| `stateless_substrate` | the substrate's state is reset before the probe | the learned-state contribution | unchanged |
| `pristine_restore` | restore returns the unlearned checkpoint | the learned-state contribution, on the reachable block | unchanged, and now measured by the corrected instrument |
| `ideal_drive` | the ALS's drive is replaced by the cue-optimal drive | the channel-leverage bound | unchanged |
| `misaligned_drive` | the cue's drive is routed to the wrong population | the alignment probe | unchanged |

### 3.3 The two new conditions, and why they are the crux

- **Identity dissociation (F5).** Within the acquisition phase the ALS-visible cue identity is drawn independently of the true cue population, with the mapping recorded and balanced. The substrate's cue-specific response is unchanged. **A correct answer under this condition cannot come from the ALS's own identity features** — it can only come from the substrate's channel. C1 is the floor for this condition: with no substrate learning, the dissociated identity should yield chance performance, and that is the control that makes C3's result attributable.
- **Outcome-blind drive (F6).** The ALS's drive is replaced by a cue-matched, label-blind drive: it maximises the substrate's readout for that cue **without** carrying the cue's reward association. **If performance survives this substitution, the ALS's own drive was not serving as a label proxy**, and the substrate's channel becomes the only remaining source of cue-specific information.

## 4. Frozen acceptance and stopping criteria

These are written **before** any data exists, and none of them may be changed afterwards.

**The experiment succeeds in the attribution sense only if all of the following hold:**

1. **The controls sit at baseline.** `full_content_shuffle` and `scale_matched_noise` must not exceed C3 by more than the preregistered minimum effect. **If they do, the run is not an attribution success and is reported as a control failure** — the same discipline that quarantined SiR-ICE's defective `pristine_restore` arm.
2. **The interaction meets the frozen statistical criteria:** `I` = C3 − C1 − C2 + C0 on the L1 basis, 95% bootstrap CI excluding 0, **Holm-adjusted p < 0.05** over the family of five, and point estimate ≥ 0.10.
3. **The capability rule is met:** ≥ 10/12-equivalent of seeds above the exact test baseline in C3, scaled by the same ratio if n changes (§5).
4. **The alignment probe is positive**, as it was in SiR-ICE (+0.3750, p = 0.0078125).
5. **Every delivered-channel receipt verifies**, including the post-substitution values for both content arms, and the receipts differ from the intact arm's in every unit.
6. **Exposure equivalence holds exactly** — the exposure ledger compares equal across all cells and arms before any result is read.
7. **The S3 restoration check passes**, with zero cross-unit violations.

**Stopping conditions (unchanged from SiR-ICE's structure):** an exposure difference, a receipt that fails to verify, a verifier failure, or a substrate failure. A unit that fails is recorded, not corrected.

**The falsifier:** if the content and noise controls sit at baseline and the interaction still fails criterion 2, then the substrate's learned state does **not** contribute to performance under this task and channel — a negative result that closes the attribution question.

## 5. Statistical plan and the seed count

The analysis is inherited unchanged: exact Wilcoxon signed-rank as primary, exact sign test as cross-check, Holm over the family of five contrasts, 95% percentile bootstrap CI, minimum effect 0.10, capability rule ≥ 10/12 seeds above the exact test baseline.

**Two facts from the power analysis determine the seed count** (`results/sir_next1_design/NEXT1_POWER_ANALYSIS.json`):

| Regime | n = 12 | n = 16 | n = 20 | n = 24 |
|---|---|---|---|---|
| **M1** — the capability rule is met (90% of seeds show the full +0.5 gain): power for a family-wise significant `I` | 0.960 | 0.999 | 1.000 | 1.000 |
| **M1** — probability of meeting the ≥10/12-equivalent capability rule | 0.889 | 0.789 | 0.867 | 0.915 |
| **M2** — the shape SiR-ICE actually occupied (7 of 12 seeds positive): power for a family-wise significant `I` | **0.540** | 0.848 | 0.958 | 0.989 |
| **M3** — an intermediate effect (9 of 12 seeds positive): power | 0.702 | 0.930 | 0.986 | 0.998 |

**The recommended seed count is 24.** The reasoning:

- The exact sign test needs **at least 8 non-zero same-direction seeds** before any contrast can survive the worst-case Holm rank, so an effect whose consistency is only 7 of 12 seeds **cannot reach family-wise significance at n = 12 at all** — which is exactly the regime SiR-ICE occupied. At n = 12 the design would be powered for the effect it *requires* but not for the effect it *observed*, and a null result would be ambiguous.
- At n = 24, power is ≥ 0.99 in the observed-shape regime and ≥ 0.915 for the capability rule, so **both a positive and a negative outcome are informative**.
- The capability rule's own probability is non-monotone in n (a "≥ 10 of 12"-shaped rule scaled to 14 of 16 is harsher than 10 of 12), which is why the rule is stated as a **ratio** (≥ 5/6 of seeds) rather than a fixed count.

**The cost of this choice is real and must be stated:** n = 24 doubles the primary matrix to 192 units before the arm set, and it forces the exact-test implementation to be frozen and validated (F2), because the reference enumeration is not computable at that n. **A precise cost estimate for the new arm set requires a regenerated cost model; the measured per-unit medians (C0 113.0, C1 121.3, C2 264.7, C3 258.8 minutes) and the acceleration multipliers (3.08–3.59× quiet-host, 2.28× at five workers) bound it but do not replace it.** That estimate is an open engineering item, not a number to be guessed here.

## 6. Required evidence discipline

- **Regression before spend.** Every correction F1–F6 is proved on the doubles — the instrument's own deterministic harness — before any real unit is run. SiR-ICE's corrective repeat did exactly this, and the pre-spend proof is the reason the repeat was interpretable.
- **Independent verification.** The bound verifier's rules are extended to cover the delivered-channel receipts, the identity-dissociation mapping and the outcome-blind drive, and each unit is verified independently of the harness that produced it.
- **Frozen package.** The instrument corrections, the preregistration and the analysis are frozen into a digest-bound package before execution; a change to any bound file after that point is a STOP.
- **Quarantine, not reinterpretation.** Any defective arm is preserved, identified and excluded, and the corrective repeat is separately authorised and separately recorded — the SiR-ICE pattern, which the owner accepted as the correct standard.
- **No retroactive rewriting.** Nothing in SiR-ICE is amended by NEXT-1's results. NEXT-1 is a new experiment with its own result root.

## 7. What NEXT-1 cannot establish

NEXT-1 is an **attribution and consistency** experiment. Even a fully successful run would not establish general reasoning, general or episodic memory, a validated trust policy, mid-episode state recovery, behaviour outside the characterised cue and channel regime, or SiR Level 2. It would establish that the substrate's learned state contributes to performance **in this task, on this channel, under controls that actually ablate the information** — which is the specific thing SiR-ICE left unresolved, and the precondition for the memory, reasoning and trust work that follows.
