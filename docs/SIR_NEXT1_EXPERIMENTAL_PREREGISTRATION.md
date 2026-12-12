# NEXT-1 — Experimental Preregistration: Channel Attribution and Execution Identity

**Status: PREREGISTRATION AND DESIGN ONLY. NOT AUTHORIZED FOR EXECUTION.**

This document is the authoritative protocol for NEXT-1. It supersedes
`docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md` as the authoritative text;
that specification is retained unchanged as the design record it was, and its
requirements **F1–F7** are carried forward here **verbatim in intent and with
their acceptance criteria made explicit**. Nothing in SiR-ICE is amended,
reinterpreted or re-run by this document.

**Branch:** `master` · **Baseline commit:** `636f35d` · **Programme status:** `docs/SIR_PROGRAMME_STATUS_2026-12-11.md`

**Execution boundary.** No NEXT-1 experimental unit may be run under this
assignment. This protocol, its instrumentation design, its schemas, its tests
and its verifier are the deliverable; execution requires the separate
authorization described in §14.

---

## 1. The question, and why it needs a new experiment

**Can we establish, through controlled execution evidence, which information
reaches the intended substrate pathway, whether the intended signal causes the
measured effects, and whether the controls genuinely isolate that causal
contribution?**

SiR-ICE could not answer it, for two reasons that are now documented rather
than assumed:

1. **The content-ablation control did not isolate the information pathway.** The
   `shuffled_response` arm permuted the cue/sugar/bitter columns but **left
   MN9_L intact**, and Amendment 2 §4.3 identifies MN9_L's presence as the only
   cue-specific substrate signal at the cue-only probe. The arm therefore did
   not remove the decisive information, and it **outperformed C3 by +0.2500**
   rather than sitting at baseline. **The attribution claim it was built to
   support is invalid** (specification §2 F3).
2. **The cue identity predicted the label in every phase.** Over P1 the harness
   built 510 sugar / 390 bitter labels with **0 of 60 mapping reversals**, and
   over P4 360 bitter / 540 sugar with again **0 of 60 reversals** (Amendment 2
   §4.4). An ALS could in principle learn the contingency from its own features
   (specification §2 F5).

**And the historical campaign has a third gap, established by the audit and
preserved as a limitation:** **none of the 240 executed `cell_run.json` artefacts
records which substrate backend actually ran** (specification §2 F7). Because the
compiled path is proven bitwise identical, this does not affect the science —
but it means the acceleration's campaign-wide benefit is **not demonstrable from
the evidence**, and it is the reason F7 is a hard requirement rather than a
nice-to-have.

### 1.1 What is established historically, and what is not

| Established (frozen, SiR-ICE) | Not established |
|---|---|
| 240 valid units: 96 primary (4 cells × 12 seeds × 2 restarts) + 120 unaffected controls + 24 corrected controls; ledger 127 entries, chain intact; 48/48 bound files verified | That the integrated effect is family-wise significant: `I = +0.2899`, 95% CI [+0.1632, +0.4149], exact Wilcoxon and sign-test p 0.015625, **Holm-adjusted p 0.078125** |
| Substrate-level learning state changes: ALS identifiers **24/24** wherever ALS learning was enabled; Icarus identifiers **24/24** wherever Icarus learning was enabled | That any cell meets the capability rule: seeds above the exact test baseline **C0/C1/C2/C3 = 2/0/2/5 of 12**, against a required 10/12 |
| Corrected R3 gap **+0.1337**, **8/24** C3 units passing; R1/R2 restoration and availability **96/96** primary units | That intact response content carries the result (the content-ablation control is invalid) |
| Alignment probe **+0.3750** (p 0.0078125); ideal-drive null; stateless-substrate **−0.2083** (p 0.0625); corrected pristine-restore after interruption **−0.1337** (p 0.125) | That the `random_channel` arm's receipt measured what ALS received (it recorded pre-replacement rates) |
| Adaptation not demonstrated: C3 mean A1 **−0.4167**, 0/24 passing; A5 erasure contrast 0.0000 | Which backend any of the 240 units ran |
| The compiled backend is **bitwise identical** to the reference through the real harness at the preregistered length, with a green path gate and a caught mutation | The programme-wide acceleration benefit (2.61× is a single-worker cost **model**; 7.00× is a pinned **trial-throughput** measurement) |
| The closed package's external substrate bindings are **exactly reproducible** by a clean worktree at the pinned commit `d403a39d` under the recorded line-ending policy | That the **live** Icarus tree still matches them: the repository has advanced to the ICARUS-ARC programme, and the binding form is platform-dependent (CRLF working-tree bytes, not blob bytes) — see decision **D8**. **AND THE ADVANCE IS MEASURED TO CHANGE THE EXPERIMENTAL BEHAVIOUR: eight SIR test modules no longer collect and thirteen further substrate tests now fail against the live tree** (gate item 9). **AND THE ROOT CAUSE IS THE SIR REPO's OWN UNPINNED COUPLING TO A MOVING EXTERNAL HEAD** |

**Sources:** `docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md`,
`results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`,
`docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md`.

**What remains unknown before NEXT-1 runs, and is what NEXT-1 is for:** whether
the substrate's learned state causes the measured behavioural effect once the
information pathway is genuinely ablated, the cue-identity shortcut is removed,
and the ALS's own drive cannot act as a label proxy.

---

## 2. Requirements F1–F7, with acceptance criteria

**Every requirement below carries the same intent as in the specification. The
criteria column makes explicit what the specification stated in prose.**

### F1 — The L1-based primary and the baseline counts

| | |
|---|---|
| **Requirement** | The primary contrasts are computed from the **L1** after-P1 minus before-P1 probe-accuracy change, as Amendment 2 §5.1 defines each cell's contribution; and the per-cell `seeds_above_baseline` counts are computed from the **raw P2 accuracy** against the exact test split's majority-class baseline. These are different measurements and are never interchanged. |
| **Implementation target** | `prototypes/sir_ice_analyser.py` — `cell_scores`, `primary_contrasts`, the supporting-measurement block. **A bound file: its change moves the package digest.** |
| **Acceptance criterion** | For every unit, the analyser's `the_L1_probe_accuracy_change` equals the unit's P2 accuracy minus its P1 accuracy, recomputed from the raw probe rows; the per-cell `seeds_above_baseline` equals the number of seeds whose mean raw P2 accuracy exceeds the exact test split's majority-class rate; **and the reported contrasts reproduce from the per-unit endpoints under the frozen statistics, with the same values as the independent recomputation.** |
| **Evidence artefact** | the analysis output, the per-unit endpoints, and a recomputation proof for every contrast. |
| **Fail-closed behaviour** | A unit whose L1 cannot be recomputed from its raw rows is **not analysable**; the run is a stopping condition, not a correction. |

### F2 — The exact-test implementation is frozen and proved equal

| | |
|---|---|
| **Requirement** | The exact Wilcoxon signed-rank implementation is **bound before the run** and proved equal to the reference enumeration. The reference enumerates 2ⁿ sign assignments, so at n = 24 one final analysis call on it would cost hundreds of millions of inner steps. |
| **Implementation target** | `prototypes/sir_ice_analyser.py`. **A bound file.** |
| **Acceptance criterion** | The bound implementation agrees with the reference enumeration **exactly** (zero difference) on a fixed validation set of at least 300 vectors with n ≤ 12 including ties, **and on every vector the final analysis actually uses**, with the comparison logged. The equivalence proof is in `scripts/sir_next1_power_analysis.py` → `validate_against_reference`, which reports `the_agrees_exactly`. |
| **Evidence artefact** | the validation output and its digest, bound into the package. |
| **Fail-closed behaviour** | If the bound implementation disagrees with the reference anywhere, the analysis is not run. |

### F3 — The content ablation covers the whole consumer-visible channel

| | |
|---|---|
| **Requirement** | The content ablation permutes **every column the consumer can read, including MN9_L**, with the amount of activity preserved, and the permutation is defined over the full consumer-visible vector rather than a subset. |
| **Implementation target** | `prototypes/sir_ice_harness.py` — `_apply_control_to_observation`. **A bound file.** |
| **Acceptance criterion** | For every unit of the arm: the delivered-channel receipt (F4) differs from the intact arm's **in every unit**; the permutation count is ≥ 1; **the MN9_L column is present in the permutation and its value is exchanged with another column's**; the multiset of delivered column rates is preserved (the amount of activity is unchanged); and the column that carries the cue-specific signal is no longer aligned with its cue. |
| **Evidence artefact** | the delivered-channel receipt with per-column before/after rates and the permutation itself. |
| **Fail-closed behaviour** | A unit in which MN9_L was not permuted is an **instrument defect**: it is quarantined, the arm is reported as non-compliant, and **no attribution claim is made from it.** |

### F4 — The delivery receipt records what the consumer received

| | |
|---|---|
| **Requirement** | The delivery receipt records the **delivered** values, post-substitution, for every arm; the pre-substitution substrate rates are recorded separately and are never evidence of delivery. |
| **Implementation target** | `prototypes/sir_ice_harness.py` — `_record_channel_receipt`, `_encode_preregistered_channel`. **A bound file.** |
| **Acceptance criterion** | For every unit: the receipt's `the_delivered_rate_hz` equals the values the channel actually carried into the consumer; for the intact arm the delivered values equal the substrate's own population means; for the substituted arms the delivered values differ from the substrate's population means in exactly the substituted columns; and the receipt is written where the channel is built, not upstream of the substitution. |
| **Evidence artefact** | the receipt, and the verifier's independent recomputation of the delivered values from the raw substrate rates and the recorded substitution. |
| **Fail-closed behaviour** | A receipt that cannot be recomputed from the raw rates and the substitution is a **stopping condition** for that arm. |

### F5 — Identity dissociation

| | |
|---|---|
| **Requirement** | An **identity-dissociation** condition in which the ALS-visible cue identity is decorrelated from the true cue population, with the mapping recorded and balanced; the substrate's cue-specific response is unchanged. |
| **Implementation target** | `prototypes/sir_ice_harness.py` — feature assembly. **A bound file.** |
| **Acceptance criterion** | **AN EXACT, DETERMINISTIC, PRE-EXECUTION TEST — **NOT A STATISTICAL INFERENCE.**** **THE VISIBLE IDENTITY IS **INDEPENDENT OF THE TRUE CUE BY CONSTRUCTION**, AND THE TEST VERIFIES THAT CONSTRUCTION RATHER THAN ESTIMATING INDEPENDENCE FROM NOISY DATA. **THE CONTINGENCY TABLE IS THE TABLE OF (TRUE CUE) × (VISIBLE IDENTITY) TRIAL COUNTS. **THE INDEPENDENCE CONDITION IS: **WITHIN EACH TRUE CUE, THE VISIBLE IDENTITY IS UNIFORM OVER THE IDENTITY SET**, **SO EACH CELL's COUNT MUST EQUAL THE BALANCED VALUE EXACTLY. **THE STATISTIC IS THE **MAXIMUM ABSOLUTE DEVIATION** OF ANY CELL COUNT FROM ITS BALANCED VALUE, **AND THE PERMITTED DEVIATION IS **ZERO**. **THE BASIS FOR THAT NUMBER IS NOT A CONVENIENCE: **THE BALANCE IS **CONSTRUCTED**, SO A DEVIATION IS NOT SAMPLING NOISE — **IT IS A VIOLATION OF THE CONSTRUCTION**, AND ANY NON-ZERO VALUE IS A DEFECT. **THE MAPPING-GENERATION AND BALANCING RULE IS FIXED BY THE DECISION **D3** AND IS EXECUTED BEFORE THE FIRST DISPATCH: **THE VISIBLE IDENTITY IS ASSIGNED BY A DETERMINISTIC, SEEDED ROTATION OVER THE IDENTITY SET WITHIN EACH CUE BLOCK, **WHOSE SEED IS THE PUBLISHED PERMUTATION SEED (D4). **THE SUBSTRATE's DELIVERED CUE POPULATION IS UNCHANGED RELATIVE TO THE INTACT CONDITION FOR THE SAME SEED; THE MAPPING IS RECORDED PER UNIT; **AND THE C1 FLOOR UNDER DISSOCIATION IS MEASURED, BECAUSE WITH NO SUBSTRATE LEARNING THE DISSOCIATED IDENTITY MUST YIELD CHANCE PERFORMANCE.** |
| **The pre-execution test** | **THE MAPPING IS GENERATED AND THE CONTINGENCY TABLE IS COMPUTED **BEFORE THE FIRST DISPATCH**, **AND THE TEST IS EXECUTED THEN: **THE MAXIMUM ABSOLUTE DEVIATION MUST BE ZERO, AND THE REALISED MAPPING MUST EQUAL THE GENERATED MAPPING EXACTLY. **THE VERIFICATION IS A RE-COMPUTATION, NOT A REPORT.** |
| **Evidence artefact** | the contingency table **with its balanced values and the computed maximum absolute deviation**, the generated mapping and its seed, the realised mapping, and the substrate's own population means for the same seed. |
| **Fail-closed behaviour** | **IF THE MAXIMUM ABSOLUTE DEVIATION IS NOT ZERO, OR THE REALISED MAPPING DIFFERS FROM THE GENERATED MAPPING, **THE UNIT IS **NOT DISPATCHED** AND **NOT PRODUCED** — **THE FAILURE IS AN INCIDENT, THE UNIT IS QUARANTINED, AND THE DISSOCIATION ANALYSIS IS **BLOCKED, NOT DEGRADED**. **THE QUALITATIVE FORM ("SHOWS NO PREDICTIVE STRUCTURE") IS **WITHDRAWN**: **IT NAMED NO TABLE, NO TEST AND NO TOLERANCE, AND A CRITERION THAT CANNOT BE FAILED DETERMINISTICALLY IS NOT A CRITERION.** |

### F6 — Outcome-blind drive

| | |
|---|---|
| **Requirement** | An **outcome-blind drive** condition in which the ALS's drive is cue-matched but label-blind, so the drive cannot serve as a label proxy. |
| **Implementation target** | `prototypes/sir_ice_harness.py` — drive assembly. **A bound file.** |
| **Acceptance criterion** | **AN EXACT, DETERMINISTIC, PRE-EXECUTION TEST. **THE DRIVE IS **LABEL-BLIND BY CONSTRUCTION**: **THE DERIVATION FUNCTION's INPUT SET **EXCLUDES THE OUTCOME**, AND THE TEST VERIFIES THAT BY RE-COMPUTATION RATHER THAN BY INFERENCE FROM NOISY DATA. **THE CONTINGENCY TABLE IS THE TABLE OF (CUE) × (OUTCOME CLASS) DRIVE VALUES. **THE INDEPENDENCE CONDITION IS: **FOR A GIVEN CUE, THE DRIVE IS **IDENTICAL** ACROSS THE OUTCOME CLASSES**, **SO THE SET OF DISTINCT DRIVE VALUES WITHIN EACH (CUE, OUTCOME) CELL MUST HAVE SIZE **ONE**, AND THE DRIVES OF THE TWO OUTCOME CLASSES FOR THE SAME CUE MUST BE **BIT-IDENTICAL**. **THE STATISTIC IS THE **NUMBER OF DISTINCT DRIVE VALUES PER (CUE, OUTCOME) CELL** (WHICH MUST BE **1**), **TOGETHER WITH THE **MAXIMUM ABSOLUTE DIFFERENCE** BETWEEN THE DRIVE OF THE TWO OUTCOME CLASSES FOR THE SAME CUE (WHICH MUST BE **ZERO**). **THE PERMITTED DEVIATION IS **ZERO**, **AND ITS BASIS IS F5's: **THE DERIVATION IS A FUNCTION OF THE CUE ALONE, SO A DEVIATION IS A VIOLATION OF THE DERIVATION, NOT SAMPLING NOISE. **THE SUBSTITUTED DRIVE IS ALSO IDENTICAL IN MAGNITUDE TO THE LEARNED DRIVE FOR THE SAME CUE — **CUE-MATCHED — **AND ITS REQUEST/RESPONSE SIGNATURE IS RECORDED. **THE EXACT DERIVATION IS FIXED BY THE DECISION **D5** AND IS: **THE DRIVE IS DERIVED FROM THE CUE IDENTITY AND THE **MAGNITUDE** OF THE LEARNED DRIVE FOR THAT CUE, **WITH THE OUTCOME EXCLUDED FROM THE DERIVATION's INPUTS.** |
| **The pre-execution test** | **THE DRIVE IS DERIVED AND THE CONTINGENCY TABLE IS COMPUTED **BEFORE THE FIRST DISPATCH**, **AND THE TEST IS EXECUTED THEN: **EVERY (CUE, OUTCOME) CELL MUST HAVE EXACTLY ONE DISTINCT DRIVE VALUE, AND THE DRIVES ACROSS THE OUTCOME CLASSES FOR EACH CUE MUST BE BIT-IDENTICAL. **THE VERIFICATION IS A RE-COMPUTATION, NOT A REPORT.** |
| **Evidence artefact** | the drive request and delivery receipts, **the contingency table with its distinct-value counts and the computed maximum absolute difference**, and the derivation's own inputs for each cue. |
| **Fail-closed behaviour** | **IF THE DRIVE IS NOT LABEL-BLIND BY THAT EXACT TEST, **THE UNIT IS **NOT DISPATCHED** AND **NOT PRODUCED** — **THE FAILURE IS AN INCIDENT, THE UNIT IS QUARANTINED, AND THE OUTCOME-BLIND ANALYSIS IS **BLOCKED, NOT DEGRADED**. **THE QUALITATIVE FORM ("CARRIES NO INFORMATION ABOUT THE CUE's REWARD ASSOCIATION") IS **WITHDRAWN**, **FOR THE SAME REASON AS F5's.** |

### F7 — Execution-backend identity, captured at the execution boundary

| | |
|---|---|
| **Requirement** | Every experimental unit records the **actual** substrate backend that ran, established **at the execution boundary** from the implementation itself — never from the configuration — and binds that identity to the artefact the execution produced. |
| **Implementation target** | `prototypes/sir_next1_execution_identity.py` (new, unbound, implemented and tested in this package) wired into the harness's receipt assembly. The harness wiring is **a bound-file change** and is part of the execution gate (§14). |
| **Acceptance criterion** | For every unit, the identity record carries: the **actual** backend id; the implementation version; the **source commit** (40 hex) and the **implementation digest** (sha256); the **probe source digest**, which must equal the implementation digest; the **dispatch count** (≥ 1) and the **last dispatch digest**, both reported by the implementation; the participating modules; the **equivalence contract** that applied; the config digest; the **receipt digest** that binds the record to the artefact; the **intended** backend id and whether the executed one matched it; **the pinned-substrate record, WHOSE PRESENCE IS **MANDATORY**;** and the record's own digest. The verifier recomputes the record digest and the receipt digest and rejects the unit on any mismatch, **AND EVERY PRODUCED RECORD IS VALIDATED AGAINST THE BOUND SCHEMA WITH A REAL VALIDATOR.** |
| **Evidence artefact** | the identity record inside the unit envelope (`docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json`), schema `sir-next1-execution-identity-v2` (`docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json`) — **VERSION 2, IN WHICH `the_pinned_substrate` IS **REQUIRED** AND **NOT NULLABLE**, BECAUSE THE RUNTIME RESOLVER REFUSES AN IDENTITY WITHOUT A PIN AND A SCHEMA THAT PERMITTED A NULL PIN WOULD DESCRIBE A RECORD THE RESOLVER CANNOT PRODUCE.** |
| **Fail-closed behaviour** | **If identity cannot be established, the unit MUST NOT BE PRODUCED.** `resolve_execution_identity` raises `IdentityEstablishmentError`; there is no "unknown backend" record, because an unknown backend is precisely the historical defect. **A unit whose executed backend differs from the intended backend is rejected from its arm's analysis and recorded as an incident** — the identity is established (we know what ran) but the assignment is void. **AND THE SUBSTRATE IS VERIFIED **BEFORE** THE FIRST DISPATCH, NOT ONLY AFTERWARDS: **THE VERIFICATION EVIDENCE IS **SEALED** — PRODUCED ONLY BY THE PINNING OPERATION, BOUND TO THE EXACT PIN RECORD — **AND THE RESOLVER **RE-PERFORMS THE VERIFICATION ITSELF**, SO A CALLER-ASSERTED VERDICT IS REFUSED AND A FORGED ONE CANNOT PASS (§14.3.2).** |
| **Historical treatment** | **The historical 240 units are NOT retrofitted with backend identities.** The limitation stands, prospectively addressed, and is reported as a boundary on the campaign-wide acceleration benefit. |

---

## 3. Hypotheses, with falsifiers

**The SiR-ICE hypotheses H1–H4 are not restated as if new.** They are carried
forward with their outcomes fixed, and NEXT-1's hypotheses are stated in terms
of what NEXT-1 can actually decide.

| ID | Hypothesis | Falsifier | Decided by |
|---|---|---|---|
| **N1-H1** | Under controls that genuinely ablate the information pathway, the substrate's learned state contributes to performance: `I = C3 − C1 − C2 + C0` (L1 basis) is positive, its 95% bootstrap CI excludes 0, its Holm-adjusted p < 0.05 over Family A, and its point estimate ≥ 0.10 | `I`'s CI spans 0 **and** its point estimate < 0.10 | Family A analysis (§9) |
| **N1-H2** | The content-ablation and noise controls **sit at baseline**: the arm's mean difference from C3 does not exceed the frozen minimum effect of 0.10, and the difference is not in the direction that would make the attribution unfalsifiable | either control exceeds +0.10 against C3 | Family B analysis (§9) — **this is the criterion SiR-ICE could not meet** |
| **N1-H3** | The ALS's own cue-identity features and its own drive are **not** the source of the measured effect: under identity dissociation (F5) and outcome-blind drive (F6), the attribution survives | under dissociation the effect disappears **and** the substrate's channel is shown to carry no cue-specific information | Family B analysis, with the dissociation floor |
| **N1-H4** | The measured effect is **caused by the substrate's learned state**, rather than by its mere presence: the state-dependent arms (stateless reset, pristine restore) remove it | the state-dependent arms do not remove the effect | Family B analysis on the reachable block |
| **N1-H5** | **Every unit's execution identity is established and consistent with its intention** | any unit's identity cannot be established, or its executed backend differs from the intended one | The F7 verifier, per unit, before any result is read |

**N1-H5 is an integrity hypothesis, not a scientific one, and it gates the whole
analysis:** if it fails, the affected units are void and the experiment reports
an instrument incident rather than a scientific result.

---

## 4. The equivalence contracts, and the instrumentation that must be able to fail

### 4.1 Two different contracts, preserved

| Substrate | Contract | What "equivalent" means | What is **not** acceptable as evidence |
|---|---|---|---|
| **Icarus** (the spiking substrate) | **E1 — exact/bitwise** | float64; per-row sequential reduction in stored index order; **no reassociation, no fast-math, no FMA**; the random stream stays in numpy, pre-drawn and pre-draw-verified; scatter-add index order preserved; the comparison must cover a **full protocol**, because plasticity is stateful | timing similarity, structural similarity, approximate output agreement, or a tolerance-based match |
| **ALS** (the hybrid GNN + state-space-model substrate) | **E2 — behavioural plus parameter hash** | **ON THREE NAMED ENDPOINTS — THE PROBE ACCURACY, THE CHANNEL's DELIVERED RATE, AND THE BEHAVIOURAL ADAPTATION — EACH WITHIN A PREREGISTERED TOLERANCE, **PLUS** THE ALS PARAMETER HASH RECORDED PER PATH** | any substitution of E1 for E2, or E2 for E1 |

**THE THREE ENDPOINTS ARE NAMED **IN THE SOURCE REQUIREMENT** — `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_REQUIREMENTS.md`
§5, `### E2 — BEHAVIOURAL: the ALS's optimiser` (LINES 472–481) — AND THIS
PROTOCOL PREVIOUSLY OMITTED THEM, WHICH WAS A DEFECT OF FIDELITY TO THE
SOURCE.** **THE PARAMETER HASH IS **NOT TOLERATED**: "A DIFFERING HASH IS A
FACT TO RECORD, NOT A DEFECT TO HIDE."** **AND THE PROGRAMME's OWN
IMPLEMENTATION FIXES THE MISMATCH CLASSIFICATION — `THE_PRE_REGISTERED_TOLERANCE`
IN `tools/sir_acceleration/sir_acceleration.py` (LINES 84–98) — INTO
**BEHAVIOURAL**, **BOUNDARY-AMPLIFIED** AND **BENIGN**: **A TOLERANCE ON THE
ENDPOINTS IS **NOT** A PERMISSION FOR THE FIRST TWO CLASSES; ONLY **BENIGN**
REPRESENTATION DIFFERENCES ARE THE TOLERANCE's SUBJECT.**

**THE NUMERIC E2 TOLERANCE IS NOT DECLARED, AND THE FULL SOURCE RECORD IS IN
`docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md`.** **WHAT THE SOURCE DOES
ESTABLISH: THE MEASUREMENT BASIS — THE THREE NAMED ENDPOINTS, THE PER-PATH
PARAMETER HASH, THE MISMATCH CLASSIFICATION, THE PAIRED FORM, AND R2's RULE
THAT THE TOLERANCE IS DECLARED **BEFORE** THE COMPARISON.** **WHAT THE SOURCE
DOES NOT ESTABLISH: THE NUMBER — AND IT CANNOT BE DERIVED FROM THE
PROGRAMME's ARTEFACTS, BECAUSE **E2 COMPARES THE ALS's GPU PATH AGAINST ITS CPU
PATH, AND THE PROGRAMME HAS NO GPU ALS PATH** (THE ENGINEERING EVIDENCE: THE
ALS "IS NOT ACCELERATED"), **SO NO MEASURED DIVERGENCE DISTRIBUTION EXISTS FROM
WHICH A BAND COULD BE DERIVED.** **THE AGENT MUST NOT INVENT A TOLERANCE: A
BEHAVIOURAL EQUIVALENCE THRESHOLD IS A SCIENTIFIC AND ENGINEERING DECISION,
AND INVENTING ONE WOULD BE EXACTLY THE KIND OF CRITERION-FABRICATION THIS
PROGRAMME FORBIDS.** **THE VALUE IS THE OWNER's OR THE INDEPENDENT REVIEWER's
TO SET, AND IT MUST BE **DECLARED AND RECORDED BEFORE ANY E2 COMPARISON** -
**DECISION **D9** - **AND UNTIL IT IS DECLARED, E2's ACCEPTANCE CRITERION IS
**BLOCKED**, NOT SATISFIED.**

**AND THE SCOPING, WHICH IS A SEPARATE FACT AND IS NOT A WAY OF DODGING THE
DECISION: **ON THE CURRENT DESIGN, NO NEXT-1 UNIT EXERCISES E2.** **E2
COMPARES TWO ALS PATHS AND THE PROGRAMME HAS ONE, SO EVERY NEXT-1 UNIT RUNS THE
ALS ON THAT SINGLE PATH. **E1 IS ON NEXT-1's CRITICAL PATH** — IT IS THE
SUBSTRATE's CONTRACT, ITS TOLERANCE IS **EXACT**, AND D6's COMBINED-TREE
RE-PROOF IS **AN E1 RE-PROOF**. **IF D6's RE-PROOF IS EVER TO COVER THE ALS's
OPTIMISER AS WELL, THEN D9 MUST BE DECIDED BEFORE D6.** **THE REVIEWER MUST
CONFIRM THIS SCOPING DETERMINATION: IT IS THE ONE PLACE WHERE THE SCOPE COULD
BE MISREAD TO AVOID A DECISION.**

**The two contracts are not interchangeable, and a record carries which one
applied** (`the_equivalence_contract` in the identity record, enforced by the
schema's enum and by the verifier).

### 4.2 The instrumentation must be able to fail

**A verifier that only ever sees correct data proves nothing.** The existing
acceptance instrument already demonstrates this, and its findings are carried
forward as requirements:

1. **Mutation proofs must be present and must DETECT.** The SiR-ICE acceptance
   instrument's re-validation recorded **69 records / 1,863 checks with 11/11
   mutation proofs DETECTED**. NEXT-1's verifier must carry an equivalent suite:
   a benign next-ULP perturbation must be **classified benign and not reported
   as identical**; a spike-count perturbation must be reported **NOT
   EQUIVALENT**; a perturbed module must not leak into the unperturbed arms;
   an absent or ambiguous marker is a **FAILURE, not a pass**.
2. **The silent wrong-answer failure must remain prevented.** The equivalence
   proof caught a binary-search key built from the COO **nonzero count
   (336,245)** instead of the **column count (40,290)** — right structure,
   silently wrong values, invisible to any timing measurement. **NEXT-1's
   instrument must hash the values it asserts on, at the point of substitution,
   and the benign case must be checked first.**
3. **The instrument must distinguish a genuine equivalence from a vacuous
   comparison.** The first harness proof ran against an unpatched tree, so every
   arm was the reference and the mutation was not caught; **it refused to
   pass**, which is how the bug was found. NEXT-1 keeps that refusal behaviour:
   the path gate must show **zero calls to the wrong implementation** on each
   arm, and the full-length equivalence proof must be **re-run against the
   corrected tree**, because a proof of a tree that is not the adopted tree
   certifies nothing.
4. **Every mutation proof's detection is recorded per unit**, in the envelope's
   `the_verification.the_mutation_proofs_detected`.

---

## 5. Design

### 5.1 Conditions

**The four learning cells are inherited unchanged**, because they are what makes
the interaction interpretable: **C0** (neither learns), **C1** (ALS only),
**C2** (Icarus only), **C3** (both). Everything else is inherited unchanged from
SiR-ICE: **60 sequences per seed**, the **24/12/24** split, **15 acquisition
episodes** per sequence per phase, **2 probe trials** per sequence, **G = 15**
unstimulated trials (**300 ms**), the same substrate checkpoints, the same
exposure ledger, the same task stream.

**NEXT-1 is a new experiment, not a re-analysis of SiR-ICE.**

### 5.2 The nine execution conditions

| Condition | Cell | Intervention | What it decides |
|---|---|---|---|
| `intact` | C0/C1/C2/C3 | none | the cell means and the interaction |
| `full_content_shuffle` | C3 | the **entire** consumer-visible channel, MN9_L included, permuted across columns with activity preserved | whether intact content is necessary (F3) |
| `scale_matched_noise` | C3 | delivered channel values replaced by scale-matched noise | whether the channel's **scale**, rather than its content, explains the effect (F4) |
| `stateless_substrate` | C3 | substrate state reset before the probe | the learned-state contribution |
| `pristine_restore` | C3 | restore returns the unlearned checkpoint | the learned-state contribution, on the reachable block |
| `ideal_drive` | C3 | the ALS's drive replaced by the cue-optimal drive | the channel-leverage bound |
| `misaligned_drive` | C3 | the cue's drive routed to the wrong population | the alignment probe |
| `identity_dissociation` | C3 | the ALS-visible cue identity decorrelated from the true cue (F5) | whether the ALS's own features carry the effect |
| `identity_dissociation` | **C1** | the same dissociation, without substrate learning | **the floor**: with no substrate learning the dissociated identity must yield chance |
| `outcome_blind_drive` | C3 | cue-matched, label-blind drive (F6) | whether the ALS's drive acts as a label proxy |

**Nine execution conditions; **thirteen cell-conditions**.** **THE COUNT IS
THIRTEEN, NOT TEN: THE `intact` CONDITION SPANS FOUR LEARNING CELLS (C0, C1,
C2, C3), THE EIGHT C3 ARMS CONTRIBUTE ONE CELL-CONDITION EACH, AND THE C1
DISSOCIATION FLOOR CONTRIBUTES ONE MORE — 4 + 8 + 1 = 13.** **EVERY COUNT IN THIS
DOCUMENT IS KEYED TO THIRTEEN: THE MATRIX, THE COUNTERBALANCING ORDER AND THE
AUDIT'S ALLOCATION.** **THE EARLIER WORDING OF "TEN" WAS WRONG, AND THE COLD
REVIEW CAUGHT IT.**

**The C1 dissociation floor is not optional: without it, the dissociation
condition has no chance-level reference and the dissociation contrast is
uninterpretable.**

### 5.3 Independent variables

| Independent variable | Levels | Held fixed across levels |
|---|---|---|
| **Learning configuration** | ALS learning on/off × Icarus learning on/off (4 cells) | task stream, exposure, seeds, substrate checkpoints |
| **Execution condition** | **the thirteen cell-conditions above** | seed, exposure, split, checkpoint policy |
| **Identity dissociation** | on/off | cue population, drive policy, exposure |
| **Drive policy** | learned / ideal / outcome-blind / misaligned | learned state, exposure, seed |
| **Channel intervention** | none / full-content shuffle / scale-matched noise | activity scale, exposure, seed |
| **Substrate state at probe** | learned / pristine-restored / stateless-reset | everything else |
| **Backend identity** | recorded, never manipulated | — |

### 5.4 Dependent measurements

| Measurement | Definition | Used for |
|---|---|---|
| **L1** | P2 accuracy minus P1 accuracy, per unit | the interaction (F1) |
| **L2 / L3** | ALS / Icarus state identifiers | participation and learning-state claims |
| **L5** | the non-learning-control contrast | the learning claim's guard |
| **R1 / R2 / R3** | restoration / availability / functional retention vs pristine restore | the retention claim |
| **A1 / A4 / A5** | adaptation change / state change / erasure contrast | the adaptation claim |
| **Raw P2 accuracy by phase** | probes, after interruption, after pristine restore, changed contingency | the capability rule and every reachable-block contrast |
| **Delivered-channel receipt** | post-substitution delivered values, requested drive, discarded spread, substitution count | F4 |
| **Participation receipts** | ALS optimiser steps and parameter hash; Icarus weight hash, edge count, total spikes | substrate participation |
| **Execution-identity record** | §2 F7 | N1-H5 |
| **Exposure-ledger entry** | episodes, labels, drives, trials, split, weight hashes, optimiser steps | exposure equivalence |
| **Execution order** | block index, position in block, permutation digest | order-effect control |
| **Environment** | host, python, SIR/ICARUS/ALS commits, worker affinity | reproducibility |

**Every derived number must have its raw rows in the envelope.** A derived
endpoint with no raw rows is not evidence.

### 5.5 Execution and substrate participation requirements

A unit is valid only if **all** of the following are present and verified:

1. **Both substrates participated**: the ALS's optimiser step count and parameter hash are present (and > 0 steps where ALS learning was enabled), and the Icarus's weight hash, edge count and spike counts are present (and the weight hash differs from the pristine hash where Icarus learning was enabled).
2. **The execution identity is established** (F7), with dispatch count ≥ 1, matching intent, and a record digest that recomputes.
3. **The delivered-channel receipt verifies** (F4) against the raw substrate rates and the recorded substitution.
4. **The exposure ledger entry compares equal** to every other unit in the same cell-condition, on episodes, labels, drives, acquisition trials, probe trials and split.
5. **The independent verifier passes** the unit's receipts, endpoints, state identities, restored identities, checkpoint selection, config digest and identity record.
6. **The S3 restoration check** passes with zero cross-unit violations.

**A unit missing any of these is invalid, is recorded as invalid, and is not
silently repaired.** Its exclusion is reported with the reason (§10).

---

## 6. F7 instrumentation design

**Module:** `prototypes/sir_next1_execution_identity.py` (implemented and tested
in this package) · **Schema:** `docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json` ·
**Envelope:** `docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json`

### 6.1 How identity is established

The implementation supplies a **probe** that reports its own identity and its
participation evidence. The probe is called **after** the execution it
describes, and the recorded identity is what the **implementation** says — the
configuration is carried only as `the_intended_backend_id`, for comparison.

```
the implementation's probe  ──▶  resolve_execution_identity(...)  ──▶  the identity record
      • the_backend_id                  • validates every field              • embedded in the unit
      • the_implementation_version      • REQUIRES dispatch_count ≥ 1         • bound to the receipts
      • the_implementation_commit       • REQUIRES probe_source_digest        • verified by
      • the_implementation_digest           == implementation_digest            verify_execution_identity
      • the_probe_source_digest        • REQUIRES a receipt digest
      • the_dispatch_count              • RAISES on any failure  ──▶ fail closed
      • the_last_dispatch_digest
      • the_participating_modules
```

### 6.2 The five design rules, and the failure each prevents

| Rule | The failure it prevents |
|---|---|
| **Identity is read from the implementation, never the configuration** | the historical gap: a configuration declaring "compiled" while the reference ran |
| **Participation must be attested** (dispatch count ≥ 1, last-dispatch digest) | a backend that never ran being credited to a unit |
| **The probe must come from the implementation it describes** (probe source digest = implementation digest) | a probe lifted from another build producing a convincing record |
| **The identity is bound to the artefact** (receipt digest; recomputed by the verifier) | an identity record belonging to a different unit's execution |
| **Fail closed** (no "unknown backend" form) | the unit being produced with an unestablished identity |

### 6.3 The four failure modes, and what each produces

| Situation | Outcome |
|---|---|
| The probe cannot establish identity (missing field, malformed digest, zero dispatches, probe from another build, probe raises) | `IdentityEstablishmentError` → **the unit is not produced** |
| The executed backend differs from the intended backend | identity **is** established; the unit is **rejected from its arm's analysis** and recorded as an incident |
| The identity record is edited after the fact | the record's own digest no longer recomputes → the verifier rejects the unit. **THE PRECISE LIMIT: THIS DETECTS AN EDIT **THAT WAS NOT ACCOMPANIED BY A RECOMPUTATION** - A COORDINATED REWRITE THAT RECOMPUTES THE DIGEST, THE RECEIPT DIGEST AND THE ARTEFACT'S OWN HASHES IS NOT DETECTED BY THE DIGEST ALONE, BECAUSE ALL OF THOSE VALUES ARE PRODUCED BY THE SAME PROCESS.** **THE DEFENCE AGAINST THAT IS AN EXTERNAL ANCHOR - THE UNIT's RECORD AND RECEIPT DIGESTS ARE APPENDED TO THE HASH-CHAINED RUN LEDGER **AT CREATION**, BEFORE THE ARTEFACT IS FINALISED - AND THAT IS AN IMPLEMENTATION REQUIREMENT IN §14.3, NOT A PROPERTY THE CURRENT INSTRUMENT HAS** |
| The probe lies about both its own digest and the implementation's | the probe's `the_probe_source_digest` and the implementation's `the_implementation_digest` ARE BOTH RETURNED BY THE SAME PROBE CALL, so **comparing them proves only that the probe is internally consistent - it is VACUOUS AGAINST AN IMPLEMENTATION THAT MISREPORTS BOTH.** **THE INDEPENDENT ANCHOR IS THE **D8 PIN**: THE PIN VERIFIES THE LOADED MODULE'S FILE AGAINST **ITS BLOB AT THE PINNED COMMIT**, DERIVED FROM THE REPOSITORY RATHER THAN FROM THE PROBE, SO A LYING PROBE CANNOT ALSO CHANGE THE PINNED FILE** |
| The identity is bound to a different artefact's receipts | the receipt digest mismatch → the verifier rejects the unit |

### 6.4 What the historical 240 units get

**Nothing.** **No backend identity is retrofitted, inferred or estimated for the
historical campaign.** The limitation is preserved and reported as a boundary on
the campaign-wide acceleration benefit (§1.1). **Prospective evidence and
historical evidence are kept distinct, and the difference is stated in every
report that cites either.**

---

## 7. Sample size, seed allocation, randomization and counterbalancing

### 7.1 The seed count and why it is 24

| Regime | n = 12 | n = 16 | n = 20 | **n = 24** |
|---|---|---|---|---|
| **M1** — the capability rule is met (90% of seeds show the full +0.5 gain): power for a family-wise significant `I` | 0.960 | 0.999 | 1.000 | **1.000** |
| **M1** — probability of meeting the ≥10/12-equivalent capability rule | 0.889 | 0.789 | 0.867 | **0.915** |
| **M2** — the shape SiR-ICE occupied (7 of 12 seeds positive): power | **0.540** | 0.848 | 0.958 | **0.989** |
| **M3** — an intermediate effect (9 of 12 seeds positive): power | 0.702 | 0.930 | 0.986 | **0.998** |

**The exact sign test needs at least 8 non-zero same-direction seeds before any
contrast can survive the worst-case Holm rank**, so an effect whose consistency
is only 7 of 12 seeds **cannot reach family-wise significance at n = 12 at all** —
exactly the regime SiR-ICE occupied. At n = 24, power is ≥ 0.989 in that regime
and ≥ 0.915 for the capability rule, so **both a positive and a negative outcome
are informative**. **24 is a multiple of 12, so the capability rule keeps exactly
the same ratio** (≥ 5/6 of seeds) rather than being inflated by a ceiling.

**Source:** `results/sir_next1_design/NEXT1_POWER_ANALYSIS.json`, produced by
`scripts/sir_next1_power_analysis.py`; the fast exact Wilcoxon used there is
**proved identical to the bound reference enumeration on 300 vectors**.

### 7.2 The matrix

| Block | Cell-conditions | Units | Formula |
|---|---|---|---|
| **Core** | 4 cells × intact | **96** | 4 × 24 seeds × 1 run |
| **Arms** | 8 C3 arms | **192** | 8 × 24 × 1 |
| **Dissociation floor** | C1 × identity dissociation | **24** | 1 × 24 × 1 |
| **Main matrix** | **13** cell-conditions | **312** | 13 × 24 seeds × 1 run |
| **Reproducibility audit** | re-runs, stratified | **24** | **ONE PER CELL-CONDITION (13) + TWO EXTRA FOR EACH OF THE FOUR ATTRIBUTION-CRITICAL ARMS (8) + TWO EXTRA FOR THE C3 INTACT CELL (2) + ONE EXTRA FOR THE C1 FLOOR (1) = 24** |
| **Total** | **13** cell-conditions | **336** | |

**Every arm is matched to the same seed as its C3 counterpart**, as the
specification requires, and the pairing is by `(seed)`.

### 7.2a The restart dimension is removed, on measured evidence

**THE RESTART DIMENSION MULTIPLIED THE COST BY TWO, AND THE HISTORICAL EVIDENCE
SHOWS IT CONTRIBUTED NOTHING.** **ALL 120 RESTART PAIRS IN THE 240 HISTORICAL
UNITS AGREE EXACTLY ON EVERY ENDPOINT (`adaptation`, `learning`, `retention`)
AND ON THE RECEIPTS** - **THE COLD REVIEW RE-COMPUTED IT FIELD BY FIELD OVER ALL
240 FILES AND FOUND 120/120.** **THE CLAIM IS DELIBERATELY QUALIFIED: THE PAIRS
ARE **NOT** BYTE-IDENTICAL AS FILES** - the path and restart metadata differ, and
one pair (`seed04`, `C3__random_channel`) differs in the `the_control_effect`
BOOKKEEPING FIELD, WHICH IS NULL IN RESTART 0 AND POPULATED IN RESTART 1 -
**AND IT IS THE MEASURED QUANTITIES THAT ARE IDENTICAL, WHICH IS WHAT THE
ANALYSIS CONSUMES.** **A SECOND RUN OF THE SAME SEED THEREFORE
ADDED NO INFORMATION TO ANY PREREGISTERED CONTRAST** - the per-seed statistic
was an average of two identical numbers - **WHILE DOUBLING THE COST OF THE
WHOLE EXPERIMENT.**

**SO THE DESIGN REPLACES IT WITH TWO THINGS THAT ARE STRONGER:**

1. **A DETERMINISM RULE, STATED RATHER THAN ASSUMED.** **A UNIT'S OUTPUT IS A
   DETERMINISTIC FUNCTION OF `(CELL-CONDITION, SEED, PINNED SUBSTRATE, PINNED
   CODE)`, AND ALL RANDOMNESS IS SEEDED FROM THE UNIT SEED.** **THE SEED
   ALLOCATION IS THEREFORE COMPLETE: THERE IS NO HIDDEN RANDOM SOURCE THAT
   COULD MAKE TWO RUNS DIFFER.**
2. **A STRATIFIED REPRODUCIBILITY AUDIT OF **EXACTLY 24 RE-RUNS**, ALLOCATED AS
   **ONE PER CELL-CONDITION (13), PLUS TWO EXTRA FOR EACH OF THE FOUR
   ATTRIBUTION-CRITICAL ARMS (`full_content_shuffle`, `scale_matched_noise`,
   `identity_dissociation`, `outcome_blind_drive`) (8), PLUS TWO EXTRA FOR THE
   C3 INTACT CELL (2) - THE CELL THAT CARRIES THE PRIMARY INTERACTION - PLUS
   ONE EXTRA FOR THE C1 DISSOCIATION FLOOR (1): 13 + 8 + 2 + 1 = 24.** **THE
   ALLOCATION IS WRITTEN OUT BECAUSE THE EARLIER PHRASING ("TWO PER
   CELL-CONDITION PLUS ONE EACH FOR FOUR ARMS") ADDS UP TO **THIRTY** OVER
   THIRTEEN CELL-CONDITIONS, AND THE COST MODEL WAS CHARGING THIRTY UNITS' WORTH
   OF TIME FOR A TWENTY-FOUR-UNIT AUDIT. THE COLD REVIEW CAUGHT BOTH.** **EACH AUDITED UNIT MUST REPRODUCE ITS ORIGINAL'S
   ENDPOINTS AND RECEIPTS BIT-FOR-BIT. A MISMATCH IS AN **INCIDENT**, NOT A
   NOISE TERM: THE AFFECTED CONDITION IS INVESTIGATED BEFORE ITS CONTRAST IS
   INTERPRETED.** **THE AUDIT IS PRE-SPECIFIED, AND ITS ALLOCATION IS FIXED
   BEFORE ANY UNIT RUNS.**

### 7.2b The audit is a genuine integrity gate, not a statistical term

**THE OWNER's CONDITION ON THE 336-UNIT SCOPE IS BINDING, AND IT IS STATED AS A
GATE BECAUSE A GATE CAN STOP AN EXECUTION AND A STATISTICAL TERM CANNOT.**

1. **EVERY AUDITED UNIT MUST REPRODUCE ITS ORIGINAL'S ENDPOINTS AND RECEIPTS
   BIT-FOR-BIT. ANY MISMATCH IS AN **INCIDENT**, AND IT IS NEVER ABSORBED INTO
   STATISTICAL VARIATION** - **NOT AVERAGED, NOT TREATED AS A SEED-LEVEL
   ANOMALY, NOT EXPLAINED AWAY BY THE STATISTICS, AND NEVER SILENTLY DROPPED.**
2. **A MISMATCH **SUSPENDS THE AFFECTED EXECUTION** IMMEDIATELY: **THE
   AFFECTED CELL-CONDITION's UNITS ARE QUARANTINED AND THE CONTRAST THEY WOULD
   SUPPORT IS **NOT ANALYSED** UNTIL THE INCIDENT IS RESOLVED.** **THE ANALYSIS
   IS BLOCKED, NOT DEGRADED.**
3. **THE DETERMINISM ASSUMPTION IS **CONDITIONAL ON THE AUDIT PASSING**.** **IF
   THE AUDIT FAILS, THE REMOVED RESTART DIMENSION IS **RESTORED** IN FULL FOR
   THE AFFECTED CONDITIONS**, BECAUSE **A DESIGN THAT ASSUMES DETERMINISM
   WITHOUT A WORKING DETERMINISM CHECK IS NOT A DESIGN THAT MAY BE RUN** - **AND
   THAT RESTORATION IS A SCOPE CHANGE, SO IT REQUIRES A FRESH AUTHORIZATION
   UNDER THE OWNER's RULE THAT AN AUTHORISATION-BOUND SCOPE MAY NOT BE CHANGED
   SILENTLY.**
4. **THE AUDIT'S ALLOCATION IS FIXED IN ADVANCE** (§7.2a) **AND ITS OUTCOME IS
   RECORDED IN THE PACKAGE**, SO THE GATE CANNOT BE NARROWED AFTER THE FACT.
5. **A NONDETERMINISM FOUND BY THE AUDIT IS A FINDING ABOUT THE HARNESS, NOT
   ABOUT THE SUBSTRATE**, AND IT IS REPORTED AS SUCH - **a harness that is not
   deterministic makes every preregistered per-seed contrast ill-defined, and
   that is a more serious defect than a failed hypothesis.**

**WHAT THE AUDIT DOES AND DOES NOT ESTABLISH — **THE TECHNICAL REVIEW's
CORRECTION, AND IT IS A CORRECTION OF THE WORDING RATHER THAN OF THE
DESIGN.**

1. **THE 24-UNIT AUDIT IS A **SAMPLED INTEGRITY GATE**, **NOT A PROOF OF
   DETERMINISM FOR EVERY UNAUDITED UNIT.** **THE DETERMINISM RULE IS A
   **STATED ASSUMPTION** FOR THE UNAUDITED UNITS, **AND THE AUDIT IS THE
   MECHANISM BY WHICH THE ASSUMPTION IS **CHECKED RATHER THAN ASSUMED**.**
2. **THE HISTORICAL 120/120 AGREEMENT IS EVIDENCE **ABOUT THE HISTORICAL
   RECORDED ENDPOINTS AND RECEIPTS**, AND IT IS **NOT** EVIDENCE ABOUT UNITS
   THAT WERE NEVER RUN. **THE CLAIM IS ABOUT THE RECORDED ENDPOINTS AND THE
   RECEIPTS, NOT ABOUT THE ARTEFACT FILES BYTE-FOR-BYTE.**
3. **NO WORD IN THIS DOCUMENT MAY BE READ AS CLAIMING THAT EVERY UNIT WILL
   REPRODUCE. **THE CLAIM IS THAT THE AUDIT IS A GENUINE GATE, THAT A MISMATCH
   STOPS THE EXECUTION, AND THAT THE ASSUMPTION IS CHECKED RATHER THAN
   ASSUMED.**

**WHAT IS NOT GIVEN UP: NO CONDITION, NO ARM, NO F-REQUIREMENT, NO ACCEPTANCE
CRITERION AND NO STATISTICAL TEST CHANGES.** **THE SEED COUNT STAYS AT 24, AND
THE POWER ANALYSIS IS UNAFFECTED, BECAUSE THE POWER ANALYSIS WAS ABOUT SEEDS
AND NOT ABOUT RESTARTS.** **THE REDUCTION IS 46% OF THE UNITS AND OF THE
COMPUTE COST.**

### 7.3 Randomization and counterbalancing

- **Seeds:** **0–23**, contiguous, the same seed space the harness already uses.
- **Runs:** **one run per (cell-condition, seed)**. **The restart dimension is
removed (§7.2a), on the measured 120/120 agreement of every endpoint and receipt, and the determinism it implied is now a stated rule verified by the 24-unit reproducibility audit. The audit's units are re-runs of already-specified
(cell-condition, seed) pairs, and their allocation is fixed in advance.
- **Execution order:** units are executed in **seed blocks**. Within each seed
  block, **the thirteen cell-conditions** are executed in an order determined by a
  **cyclic Latin square over the **thirteen** cell-conditions**, with the starting offset
  advanced by the seed index and the whole permutation generated by a published,
  seed-fixed PRNG. **Each cell-condition occupies each position exactly once across
thirteen consecutive seeds**, so a position effect cannot align with a
condition.
- **The permutation is published in advance** (its digest is in the package
  manifest) and **every unit records its block index, its position in the block
  and the permutation digest**, so the realised order is checkable after the
  fact.
- **Host drift is controlled by interleaving, not by blocked runs**: the arms are
  interleaved with the intact condition inside each block, because the
  acceleration work showed the reference path's absolute timings move by 14–18%
  with host state, and that host drift was 12–23× smaller than the between-arm
  gap in the quiet-host proof.

### 7.4 Cost, stated as a model and not as a measurement

**This is a derived estimate, and its basis is the SiR-ICE live run's measured
per-unit medians** (C0 113.0, C1 121.3, C2 264.7, C3 258.8 min/unit) **plus the
regenerated cost model's corrected single-worker factors** (C0 3.71×, C1 1.78×,
C2 3.97×, C3 2.50×). **The per-unit and per-cell figures are measurements; the
programme totals are a model, and the concurrent-worker programme figure is not
measured at all.** The machine-computed figures are in
`results/sir_next1_design/NEXT1_COST_ESTIMATE.json`, and the owner must accept
or reject the scope on that basis.

| Scope | Units | Reference single-worker | Compiled single-worker (model) |
|---|---|---|---|
| **The reviewed recommendation (§7.2a)** | **336** | **1,274.1 h (53.1 days)** | **503.8 h (21.0 days)** |
| The main matrix alone | 312 | 1,179.8 h (49.2 days) | 466.1 h (19.4 days) |
| The original design, before the review | 624 | 2,359.6 h (98.3 days) | 932.1 h (38.8 days) |

**THE REDUCTION IS 46% OF THE UNITS AND OF THE COMPUTE, AND IT COSTS NOTHING
SCIENTIFICALLY: IT REMOVES A DIMENSION THAT THE HISTORICAL EVIDENCE SHOWS WAS
INFORMATIVELY EMPTY, AND REPLACES IT WITH A RULE AND AN AUDIT.**

**THE AUDIT's FIGURE WAS CORRECTED DOWNWARD BY THE COLD REVIEW'S ARITHMETIC
FINDING: THE ORIGINAL ALLOCATION TEXT ("TWO PER CELL-CONDITION PLUS ONE EACH FOR
FOUR ARMS") ADDS UP TO **THIRTY** UNITS OVER THIRTEEN CELL-CONDITIONS, AND THE
COST MODEL WAS CHARGING THIRTY UNITS' WORTH OF TIME FOR A TWENTY-FOUR-UNIT
AUDIT. THE ALLOCATION IS NOW WRITTEN OUT TO SUM TO EXACTLY 24 (§7.2a), THE COST
MODEL CHARGES EXACTLY THOSE 24 UNITS, AND THE BUILDER REFUSES TO BUILD IF THE
ARITHMETIC DOES NOT CLOSE. THE 336-UNIT TOTAL IS UNCHANGED; THE COST IS
1,274.1 h RATHER THAN 1,295.4 h.**

---

## 8. Evidence and artefact schema

**Per unit** (`docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json`): the unit
identity and condition flags; the embedded execution-identity record; the
receipt digest and config digest; the exposure-ledger entry; the corrected
measurements; the raw evidence (probe rows, delivered-channel receipt,
participation receipts); the execution order; the environment; and the
verification verdict with the number of mutation proofs detected.

**Per run**: a result root unique to NEXT-1 (`results/sir_next1_runs/`), an
append-only execution ledger in the same hash-chained form as SiR-ICE's, and a
run-level summary that records, per cell-condition, the unit count, the
valid/invalid counts and the reasons.

**Digest discipline**: every artefact is bound by its sha256 in the run's
manifest; the identity record is bound to the artefact by the receipt digest;
the ledger binds the entries; and the package binds the instrument.

---

## 9. Statistical analysis plan

**The analysis is performed ONCE, on the complete matrix, after execution.**
There is no interim analysis, no optional stopping, and no analysis of a
subset on grounds of its result. Stages, if the execution is staged for
operational reasons, are **execution order only** and carry no analytic
flexibility.

### 9.1 Family A — the primary family (5 contrasts)

`C1−C0`, `C2−C0`, `C3−C1`, `C3−C2`, and `I = C3−C1−C2+C0`, each on the **L1
basis** (F1), per seed (one run per seed, §7.2a).

| Element | Specification |
|---|---|
| Primary test | exact Wilcoxon signed-rank, on the **bound implementation** (F2) |
| Cross-check | exact sign test |
| Multiplicity | Holm over the five contrasts |
| α | 0.05 |
| Interval | 95% percentile bootstrap (10,000 resamples), as inherited |
| Minimum effect | 0.10 (absolute), inherited unchanged |
| Capability rule | **≥ 5/6 of seeds above the exact test baseline in C3** (≥ 20 of 24), inherited as a ratio from the ≥ 10/12 rule |
| Baseline | the majority-class rate of the **exact test split**, computed per cell; never assumed to be 0.5 |

### 9.2 Family B — the secondary family (arm contrasts)

The eight C3 arm contrasts against their matched intact C3, plus the
dissociation-floor contrast, are analysed in **one Holm family of nine**, on the
same statistics. **The primary and secondary families are corrected separately,
and both are reported.**

**The control-compliance criterion (N1-H2) is a magnitude criterion, not a
significance test**, because "the control sits at baseline" is a statement about
the control's behaviour, not about a null hypothesis:

| Criterion | Value | Source |
|---|---|---|
| The arm's mean difference from C3 must not exceed | **+0.10** | the inherited minimum-effect threshold |
| The 95% bootstrap CI's upper bound must not exceed | **+0.25** | **NEW — flagged for reviewer sign-off as decision D2 (§15)** |

**If either part fails for `full_content_shuffle` or `scale_matched_noise`, the
attribution claim is void for that arm**, and the run is reported as a **control
non-compliance**, not as a scientific result.

### 9.3 Reachable-block contrasts

The `pristine_restore` arm's intervention is downstream of P2, so its primary
comparison is on **`probes_after_interruption`**, and its P2 contrast is
**structurally zero by construction** — **not a null result**. This is inherited
from the SiR-ICE reporting and is not changed.

### 9.4 What is reported regardless of outcome

Every contrast is reported with its mean, its CI, its exact Wilcoxon p, its
sign-test p, its Holm-adjusted p, its per-seed values, and its unit count.
**A contrast that fails is reported with the same completeness as one that
passes.**

---

## 10. Acceptance, rejection, exclusion and incident handling

### 10.1 Per-unit validity

A unit is **valid** iff §5.5's six requirements hold. An invalid unit is
**recorded as invalid, with the reason**, and is excluded from the analysis. **It
is not repaired, not imputed, and not silently dropped.**

### 10.2 Experiment-level acceptance

The attribution claim is made **only if all eight of the following hold**
(the specification's seven criteria with the audit gate added as A8, and with
their criteria made explicit):

| # | Criterion |
|---|---|
| **A1** | The content and noise controls sit at baseline (§9.2's magnitude criterion) |
| **A2** | `I` (L1) has a 95% bootstrap CI excluding 0, **Holm-adjusted p < 0.05** over Family A, and point estimate ≥ 0.10 |
| **A3** | The capability rule is met: ≥ 20 of 24 seeds above the exact test baseline in C3 |
| **A4** | The alignment probe is positive (aligned exceeds misaligned, in the same direction as SiR-ICE's +0.3750) |
| **A5** | Every delivered-channel receipt verifies, and the substituted arms' receipts differ from the intact arm's **in every unit** |
| **A6** | Exposure equivalence holds **exactly** across all cells and arms, compared before any result is read |
| **A7** | The S3 restoration check passes with zero cross-unit violations |
| **A8** | **THE REPRODUCIBILITY AUDIT PASSES: EVERY AUDITED UNIT REPRODUCES ITS ORIGINAL's ENDPOINTS AND RECEIPTS BIT-FOR-BIT (§7.2b). A MISMATCH **SUSPENDS THE AFFECTED EXECUTION** AND IS AN INCIDENT, NEVER A STATISTICAL TERM** |

**A failure of A1, A5, A6, A7 or A8 is an instrument or integrity failure, and the
scientific criteria A2–A4 are then not evaluated at all.** A failure of A2, A3
or A4 with A1, A5, A6, A7 satisfied is a **scientific** outcome, and §11
governs what may be said.

### 10.3 Stopping conditions

An **exposure difference**, a **receipt that fails to verify**, a **verifier
failure**, a **substrate failure**, an **execution identity that cannot be
established**, or a **mutation proof that fails to detect** — each is a stopping
condition. **The run stops, the cause is recorded, and the affected units are
quarantined.**

### 10.4 Incident handling

The SiR-ICE pattern is retained, because the owner accepted it as the correct
standard:

1. **Quarantine, not reinterpretation.** The defective artefacts are preserved, identified by a quarantine record, and excluded from evidence.
2. **A corrective repeat is a separate authorization.** It is separately granted, separately recorded in the ledger, and separately reported. **It is never folded into the original run's results.**
3. **The original results stay in the record** as superseded, not erased.
4. **No retroactive rewriting.** Nothing in SiR-ICE, and nothing in NEXT-1's original run, is amended by a later run's results.
5. **A determinism-audit mismatch suspends the affected execution.** **WHEN AN AUDITED UNIT FAILS TO REPRODUCE ITS ORIGINAL BIT-FOR-BIT (§7.2b), THE AFFECTED CELL-CONDITION's UNITS ARE QUARANTINED, THE CONTRAST THEY WOULD SUPPORT IS **NOT ANALYSED**, AND THE EXECUTION IS SUSPENDED PENDING INVESTIGATION.** **THE MISMATCH IS NEVER ABSORBED INTO STATISTICAL VARIATION** - **NOT AVERAGED, NOT TREATED AS A SEED-LEVEL ANOMALY, AND NEVER SILENTLY DROPPED** - **AND IF THE DETERMINISM ASSUMPTION IS FOUND TO HAVE FAILED, THE REMOVED RESTART DIMENSION IS **RESTORED** FOR THE AFFECTED CONDITIONS, WHICH IS A SCOPE CHANGE AND THEREFORE REQUIRES A FRESH AUTHORIZATION.**

### 10.5 Exclusion rules

| Exclusion | Rule |
|---|---|
| A unit failing any §5.5 requirement | excluded, with the reason recorded |
| A cell-condition whose exposure ledger differs from the others | **stopping condition**, not a quiet exclusion |
| An arm failing A1 | excluded from the attribution claim; reported as non-compliance |
| A dissociation or outcome-blind-drive unit whose contingency remains predictive | excluded from that condition's analysis, with the reason recorded |
| Any imputation of a missing endpoint | **prohibited** |
| Any replacement run | **only** under a separate authorization, and reported separately |

---

## 11. Negative, inconclusive and failed-result handling

**The decision table is frozen before execution, so the outcome cannot be
selected after the fact.**

| Outcome | Condition | What may be claimed | What may not be claimed |
|---|---|---|---|
| **Attribution supported** | **A1–A8 all hold** (A8 included: the determinism audit must have passed) | "Under controls that ablate the information pathway, the substrate's learned state contributed to performance in this task and channel, with the interaction meeting the preregistered criteria." | anything about general reasoning, general memory, or Level 2 |
| **Attribution not supported (negative)** | A1, A5, A6, A7 hold; A2 fails | "With the controls at baseline and the receipts verifying, the substrate's learned state did **not** contribute to performance under this task and channel." **This closes the question negatively and is a scientific result.** | that the effect is absent in general; that the substrate is incapable |
| **Control non-compliance** | A1 fails | "The content-ablation and noise controls did not sit at baseline, so the design could not isolate the information pathway. The attribution question remains open." **No attribution claim, positive or negative.** | any attribution claim whatsoever |
| **Inconclusive** | A1, A5, A6, A7 hold; A2's CI spans 0 or its Holm p ≥ 0.05 **while** its point estimate is below the 0.10 minimum | "The result is inconclusive: the estimate is positive but does not meet the frozen criteria." | that there is no effect; that there is an effect |
| **Instrument incident** | A5, A6, A7, or N1-H5 fails | "The run was stopped by an instrument or integrity failure; the affected units are quarantined and the question is unresolved." **No scientific claim.** | any scientific claim from the affected units |
| **Capacity rule missed** | A3 fails with A2 satisfied | "The interaction met the frozen statistical criteria, but the capability rule was not met: fewer than 20 of 24 seeds exceeded the exact test baseline." **Both facts are reported, and the capability claim is not made.** | that the system has the capability |

---

## 12. Reproducibility requirements

1. **The preregistration, the instrumentation, the schemas and the analysis are frozen into a digest-bound package before execution.** A change to any bound file after that point is a **STOP**.
2. **The protocol digest** is the sha256 of this document, recorded in the package manifest.
3. **The implementation commits** for the SIR repository and for both substrate repositories are recorded per unit, in the envelope's environment block, and **verified against the manifest-pinned substrate heads** — not against the live heads, which have since moved. **The pinned state must be RECONSTRUCTIBLE: a clean worktree at the pinned commit, under the recorded line-ending policy, must reproduce every bound digest, and that reconstruction is proved before execution (gate item §14.3.9, decision D8).**
4. **The equivalence re-proof**: because F1–F7 change the instrument, **the full-length in-harness equivalence proof must be re-run against the corrected tree** (the combined-tree proof), with the path gate green and the mutation caught, before any NEXT-1 unit runs. **A proof of a tree that is not the adopted tree certifies nothing.**
5. **The ledger** is append-only and hash-chained, in the SiR-ICE form, and every unit's entry carries its artefact digest and its identity record digest.
6. **The environment** is captured per unit: host, python version, the three repository commits, and the worker's logical-processor affinity (pinning is output-neutral, and where the arithmetic happened is part of the record).
7. **The seed list, the block permutations and the arm order** are published in advance and recorded per unit.
8. **The analysis** is bound to the frozen exact-test implementation (F2) and reproduces from the per-unit endpoints under the frozen statistics, with an independent recomputation.

---

## 13. What NEXT-1 cannot establish

NEXT-1 is an **attribution and consistency** experiment. Even a fully successful
run would not establish general reasoning, general or episodic memory, a
validated trust policy, mid-episode state recovery, behaviour outside the
characterised cue and channel regime, or SiR Level 2. It would establish that
the substrate's learned state contributes to performance **in this task, on this
channel, under controls that actually ablate the information** — which is the
specific thing SiR-ICE left unresolved, and the precondition for the memory,
reasoning and trust work that follows.

**It also cannot repair the historical evidence gap.** The 240 SiR-ICE units
will still record no backend, and the campaign-wide acceleration benefit will
still not be demonstrable from them. F7 is prospective by design.

---

## 14. The execution gate

**This document is not an execution authorization, and neither is its approval,
nor the completion of the instrumentation, nor the passing of the independent
review.** Each of those is a separate gate, and all of them are listed here so
that none of them can be mistaken for another.

### 14.1 What a future execution authorization must contain

| Item | Requirement |
|---|---|
| **Scope** | **exactly the 336 units** of §7.2: 4 cells × intact, 8 C3 arms and the C1 dissociation floor at seeds 0–23, one run each, **plus the 24-unit reproducibility audit**. **THE OWNER'S D1 DECISION MAY CHANGE THE COUNT; IT MAY NOT ADD A CONDITION, AN ARM OR A CLAIM THAT THE PROTOCOL DOES NOT DEFINE** |
| **Instrument commits** | the implementation commits for F1–F7, with their digests |
| **Package digest** | the digest of the rebuilt, digest-bound package containing the corrected instrument, this preregistration and the analysis |
| **Protocol digest** | the sha256 of this document, and it must equal the manifest's |
| **Seed list and order** | the published seed list, the block permutations and their digest |
| **Pre-execution integrity checks** | §14.3 |
| **Result root** | a new root unique to NEXT-1 (`results/sir_next1_runs/`) — **no unit may be written into SiR-ICE's result root** |
| **G10 scope consumption** | the successor scope's ceiling must be recomputed and authorized for the new unit count; **the exhausted SiR-ICE scope is not reopened by this document** |
| **Explicit statement** | that no unit may run until the grant names the package digest, the protocol digest and the unit count |

### 14.2 Required independent review

The independent review is of **this preregistration and the instrumentation
design**, before any implementation is written. Its checklist is
`docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md`. **The review must be performed
by someone other than the author of the protocol, and its findings recorded in
the package manifest.** **A review that identifies a defect sends the protocol
back to revision; it does not authorise execution.**

### 14.3 Required pre-execution integrity checks

**AND TWO IMPLEMENTATION REQUIREMENTS THAT THE COLD REVIEW'S FINDINGS MAKE
EXPLICIT: (i) **EACH UNIT's IDENTITY RECORD AND RECEIPT DIGESTS ARE APPENDED TO
THE HASH-CHAINED RUN LEDGER **AT CREATION**, BEFORE THE ARTEFACT IS FINALISED**,
SO THAT A COORDINATED REWRITE IS DETECTED EXTERNALLY; AND (ii) **THE EXECUTION
PATH IS WIRED TO THE PIN** - THE HARNESS MUST CALL THE PINNED LOADERS WITH THE
PINNED ROOT AND THE PIN GUARD'S VERIFICATION, SO THAT THE PIN IS **ENFORCED IN
THE EXECUTION** AND NOT ONLY AVAILABLE IN THE LIBRARY. **BOTH ARE
IMPLEMENTATION DELIVERABLES THAT MUST BE COMPLETE, AND COMMMITTED, BEFORE ANY
EXECUTION - THE PROTOCOL'S CLAIM THAT D8 IS "IMPLEMENTED" REFERS TO THE
MECHANISM AND ITS TESTS, NOT TO A WIRED EXECUTION PATH, AND §9.1's TABLE IS
CORRECTED TO SAY SO.**

**AND THE AUDIT'S INTEGRITY GATE (§7.2b) IS BOTH A PRE-EXECUTION CONDITION AND
AN IN-EXECUTION GATE: THE AUDIT's ALLOCATION MUST BE FIXED IN THE PACKAGE BEFORE
ANY UNIT RUNS, AND ITS OUTCOME MUST BE PASSED BEFORE THE AFFECTED CONTRASTS ARE
READ.**

1. The full-length, combined-tree in-harness equivalence proof passes, with the path gate green and the mutation caught (§12.4).
2. The bound exact-test implementation is proved equal to the reference enumeration on the validation set **and on every vector the final analysis will use** (F2).
3. Every F1–F7 correction is **proved on the doubles** — the instrument's own deterministic harness — before any real unit is run.
4. The verifier's mutation suite **detects** every seeded mutation (the SiR-ICE baseline was 11/11 detected on 1,863 checks).
5. The execution-identity module's tests pass, including the fail-closed path and every tamper case.
6. The package's 48 bound files verify, the register is unchanged, and the ledger's chain is intact.
7. **No NEXT-1 execution artefact exists** — the verifier asserts that the NEXT-1 result root is empty, so the state "not yet run" is machine-checked rather than asserted.
8. The authorisation state records **no** execution authority: the NEXT-1 manifest lives under `authorization/ungranted/`, and no NEXT-1 grant exists.
9. **THE EXECUTION RUNS FROM A WORKTREE AT THE PINNED SUBSTRATE COMMIT, NEVER FROM A MOVING LIVE TREE — **AND THIS IS NOT A HYPOTHETICAL PRECAUTION: THE ICARUS REPOSITORY HAS ADVANCED PAST THE PINNED COMMIT, AND THE ADVANCE IS **MEASURED** TO CHANGE THE EXPERIMENTAL BEHAVIOUR.** **THE LIVE TREE HAS DROPPED `WINDOW_HOPS_LEG1` FROM `fly/plasticity.py`, WHICH THE SiR REPO's M1 CODE IMPORTS, SO **EIGHT SIR TEST MODULES NO LONGER COLLECT**; **AND THIRTEEN FURTHER TESTS THAT EXERCISE THE REAL SUBSTRATE NOW FAIL** — THE READOUT AND CUE-POPULATION RECEIPTS, THE HARNESS's TWO REAL PASS-THROUGHS, THE SHUFFLED-ARM CHANNEL TEST, THE VERIFIER's FINGERPRINT TESTS, THE EXTERNAL-REPOSITORY UNTOUCHED TEST, THE PACKAGE's LIVE-DIGEST TEST, AND THE V6 ANALYSIS INTEGRATION. **NONE OF THAT TOUCHES THE FROZEN EVIDENCE** — the artefacts, the ledger and the package's bindings are intact, and the pinned commit reproduces them exactly — **BUT IT MEANS THAT **NO EXPERIMENT MAY RUN AGAINST THE LIVE SUBSTRATE TREE**, BECAUSE IT WOULD NOT BE THE EXPERIMENT THE PREREGISTRATION DESCRIBES.**** **THE COMPATIBILITY OF THE PINNED TREE WITH THE SiR REPO's OWN TESTS MUST THEREFORE BE PROVED AS A PRE-EXECUTION CHECK. **IT IS NOW CHECKED MECHANICALLY, IN TWO TIERS.**

* **THE ROOT CAUSE IS IDENTIFIED, AND IT IS THE SiR REPO's OWN COUPLING.** `scripts/m1_repeatability.py` INSERTS THE **LIVE** EXTERNAL REPOSITORY INTO `sys.path` AT IMPORT TIME - `sys.path.insert(0, r"C:/Users/user/fly-cognition")` - AND **THERE ARE 41 SUCH HARD-CODED EXTERNAL-PATH REFERENCES ACROSS THE REPOSITORY.** **THE SiR CODE IS THEREFORE BOUND TO A MOVING EXTERNAL HEAD WITH NO VERSION PINNING, AND THE EXTERNAL REPOSITORY'S ADVANCE IS EXACTLY WHAT BROKE IT.**
* **THE HARD TIER IS THE EXECUTION PATH** - THE HARNESS, THE INTEGRATION LAYER, THE NEXT-1 SCRIPTS AND THE GATE - **AND IT IS A FAILURE IF THE PINNED COMMIT DOES NOT DECLARE EVERY SYMBOL THE EXECUTION PATH IMPORTS.** **THE PINNED COMMIT SATISFIES IT TODAY.**
* **THE INFORMATIONAL TIER IS THE WHOLE REPOSITORY**, AND **IT IS A NOTE, NEVER A FAILURE.** `fly.dynamics.lif_stateful` IS **THE SiR REPO's OWN REFERENCE IMPLEMENTATION**, KEPT UNDER `requirements/reference/` AND COPIED INTO A WORK TREE BY THE PROTOTYPES - **IT HAS NEVER EXISTED IN THE ICARUS REPOSITORY** - **SO ITS ABSENCE FROM THE PINNED COMMIT IS CORRECT, NOT A DEFECT.** **AND ANY SYMBOL THE LIVE TREE HAS DROPPED IS REPORTED, BECAUSE THAT IS THE OBSERVABLE SYMPTOM OF THE ADVANCE.**
* **THE REQUIREMENT THIS CREATES FOR NEXT-1's IMPLEMENTATION: THE EXECUTION PATH MUST RESOLVE THE SUBSTRATE FROM THE PINNED WORKTREE, PARAMETERISED BY THE MANIFEST - **NOT BY A HARD-CODED LIVE PATH.** **THE CURRENT HARD-CODED INJECTION MUST BE REPLACED IN THE NEXT-1 EXECUTION PATH BEFORE ANY EXECUTION.**

### 14.3.1 D8's five properties, and where each is now enforced

**THE ENFORCEMENT IS **NOW** OVER EVERY MODULE THE EXECUTION ACTUALLY LOADS
FROM THE PINNED ROOT, NOT ONLY OVER THE ENUMERATED LIST. **THIS WAS A REAL
DEFECT, FOUND BY THE SECOND COLD REVIEW: THE VERIFICATION ITERATED THE
ENUMERATED `the_modules` AND `the_files`, SO A MODULE THE EXECUTION LOADED BUT
THE MANIFEST DID NOT ENUMERATE **WAS NEVER BLOB-CHECKED** - **THE PROVEN
BYPASS: PIN A PACKAGE LISTING ONLY ITS TOP MODULE AND ITS `__init__.py`, IMPORT
A SUBMODULE, EDIT THE SUBMODULE IN PLACE, AND THE VERIFICATION PASSED. THE
CONCRETE INSTANCE WAS `fly/dynamics/__init__.py`, WHICH IS LOADED AS THE PARENT
OF THE ENUMERATED `fly.dynamics.lif` AND WAS NOT IN THE BINDING.** **THE
VERIFICATION NOW (i) COLLECTS **EVERY** MODULE IN `sys.modules` WHOSE FILE LIES
INSIDE THE PINNED ROOT, (ii) **FAILS CLOSED** IF ANY MODULE UNDER A PINNED
PACKAGE NAME WAS LOADED FROM **OUTSIDE** THE ROOT, AND (iii) COMPARES **EACH**
LOADED FILE WITH **ITS OWN BLOB AT THE PINNED COMMIT**. **THE BYPASS IS NOW A
REGRESSION TEST.**

**WHAT IS IMPLEMENTED IS THE **MECHANISM** AND ITS **TESTS**; WHAT IS NOT YET
IMPLEMENTED IS THE **WIRING INTO THE EXECUTION PATH**, WHICH IS AN
IMPLEMENTATION DELIVERABLE REQUIRED BEFORE EXECUTION (§14.3) AND IS WHY **D8
REMAINS OPEN.** **THE VERIFIER CHECKS ALL FIVE PROPERTIES AT THE MECHANISM
LEVEL, AND THE COLD REVIEW'S FINDINGS ARE WHAT PROVED THAT A MECHANISM-LEVEL
CHECK IS NOT AN ENFORCEMENT-LEVEL ONE.**

| # | Property | Enforcement | Verified by |
|---|---|---|---|
| **1** | **The manifest identifies the exact pinned substrate commit** | `the_pinned_substrate` in the package manifest: the repository, the commit, the worktree root, the per-file **blob** digests and the module names, for **both** substrates. The commits are the ones the frozen SiR-ICE equivalence proof was run against | the verifier re-derives every blob digest from the repository and fails if one does not reproduce |
| **2** | **The execution process resolves imports from that pinned worktree** | `prototypes/sir_next1_substrate_pinning.py`: `prepare_pinned_worktree` creates the worktree at the pinned commit and **reuses it only if it is verifiably at that commit**; `run_with_pinned_substrate` purges any already-imported substrate modules, puts the pinned roots at the front of `sys.path`, and **yields the loader keyword arguments that bind the frozen loaders to the pinned root**. **AND THE FROZEN BOUND FILES ARE NOT EDITED TO CARRY THE PIN: `src/integration/icarus_real.py` AND `src/integration/als_real.py` ARE BOUND FILES OF THE CLOSED SiR-ICE PACKAGE, AND BOTH LOADERS ARE **ALREADY PARAMETERISABLE** (`load_real_icarus(repo=…)`, THE ALS LOADER'S `repo=`), SO THE PIN IS PASSED TO THEM AS AN ARGUMENT. **EDITING THEM WOULD HAVE BROKEN THE CLOSED PACKAGE's 48-FILE BINDING, AND THE AUDIT's WHOLE POINT IS THAT FROZEN EVIDENCE IS NOT REWRITTEN.** THE ONE UNBOUND FILE THAT CARRIES THE ENVIRONMENT RESOLUTION IS `scripts/m1_repeatability.py` - THE M1 SCRIPT THAT HARD-CODED THE LIVE PATH | the verifier checks that the frozen loaders still expose their parameterisation, that neither carries a pinning edit, and that the unbound M1 script resolves from the environment |
| **3** | **No live external path can silently override the pinned implementation** | **THE PIN GUARD PURGES ANY ALREADY-IMPORTED SUBSTRATE MODULES** - because a module cached in `sys.modules` is invisible to `sys.path` and would silently keep the live implementation - **and then verifies the PATH EACH LOADED MODULE ACTUALLY CAME FROM.** A module loaded from outside the pinned root is a hard failure | the verifier's static checks, plus the mutation tests |
| **4** | **The actual loaded implementation is recorded** | `pin_record` reports the pinned root, the commit, the per-file digests, **the resolved module paths**, and the shadowing scan. **The identity record carries it** as `the_pinned_substrate`, so the pin is inside the artefact's own digest | the record's digest recomputes, and `verify_execution_identity` re-verifies it |
| **5** | **A mismatch causes a hard execution failure** | `SubstratePinningError` on any path or digest mismatch; **the identity module converts it into an `IdentityEstablishmentError`, so the unit is NOT PRODUCED** - the fail-closed path | the mutation tests |

**THE EIGHT MODULES THE EXTERNAL ADVANCE BROKE ARE COVERED MECHANICALLY, NOT
DESCRIBED.** **THE VERIFIER CREATES THE PINNED WORKTREE, COPIES THE SiR
REPO's OWN REFERENCE MODULE (`requirements/reference/lif_stateful.py`) INTO IT
EXACTLY AS THE PROTOTYPES COPY IT, SETS THE PINNED ROOT IN THE ENVIRONMENT, AND
COLLECTS ALL EIGHT MODULES AGAINST IT.** **MEASURED RESULT: ALL EIGHT COLLECT,
149 TESTS IN TOTAL, WHERE AGAINST THE LIVE TREE NONE OF THEM COLLECTED.**
10. **The substrate state is reconstructible, not merely digest-matched.** The closed package binds the two external substrates in **different forms**: the **ALS** by **blob bytes** at the recorded commit, and the **Icarus** by **checked-out (CRLF) bytes** at the recorded commit, because that repository's policy is `core.autocrlf=true`. **The Icarus repository has meanwhile advanced to the ICARUS-ARC programme, so its live files no longer match the frozen bindings** — yet a checkout at the pinned commit reproduces every Icarus bound digest exactly. **A binding that cannot be reconstructed is a binding that cannot be honoured, so the reconstruction is proved before execution, and NEXT-1 records the bindings in one platform-independent form: the commit, the per-file blob digests at that commit, the line-ending policy, and a reconstruction proof.**

### 14.3.2 The technical review's three pin findings, and where each is now enforced

**A SOURCE-LEVEL TECHNICAL REVIEW OF THE SUBMITTED PACKAGE RETURNED IT FOR
REVISION WITH THREE CRITICAL FINDINGS ABOUT THE PIN, **AND EVERY ONE OF THEM IS
NOW A REGRESSION TEST.** **THE FINDINGS WERE NOT ABOUT THE PIN's ARCHITECTURE
BUT ABOUT **WHO WAS ALLOWED TO SAY THAT THE PIN HAD BEEN VERIFIED** — **WHICH
IS THE DIFFERENCE BETWEEN A MECHANISM AND AN ENFORCEMENT.**

| # | The finding | The correction |
|---|---|---|
| **1** | **THE FABRICATED PIN-VERDICT BYPASS.** `resolve_execution_identity` accepted a caller-supplied `the_pin_verification` mapping whenever its verdict said `PINNED`; **recomputing the pin record's own digest does not establish that the loaded modules were verified**; **and the package verifier itself supplied a synthetic pin record and a fabricated verdict, which demonstrated nothing about the mechanism** | **CALLER-ASSERTED VERDICTS ARE NO LONGER ACCEPTED.** **THE EVIDENCE IS **SEALED** — PRODUCED ONLY BY THE PINNING OPERATION, **BOUND TO THE EXACT PIN RECORD**, AND **THE RESOLVER RE-PERFORMS THE VERIFICATION ITSELF**, SO EVEN FORGED EVIDENCE CANNOT PASS UNLESS THE SUBSTRATE REALLY IS THE PINNED ONE; **AND STALE, INCOMPLETE OR MISMATCHED EVIDENCE IS REFUSED.** **THE VERIFIER's SUCCESSFUL TEST NOW USES A **GENUINE TEMPORARY GIT REPOSITORY, A REAL PINNED WORKTREE, A REAL IMPORTED MODULE AND THE REAL VERIFICATION OPERATION** |
| **2** | **THE VERIFICATION RAN AFTER THE EXPERIMENT.** The pin context managers performed their verification in their `finally` blocks, so a failure could not prevent the dispatch | **THE VERIFICATION IS NOW A GATE **IN FRONT OF** THE DISPATCH.** **THE CONTEXT MANAGER YIELDS A `PinnedExecution`; THE DISPATCH GOES THROUGH IT AND IS **REFUSED** UNLESS THE PRE-DISPATCH VERIFICATION PASSED; **THE VERIFICATION IS RE-PERFORMED AT THE MOMENT OF EVERY CALL**; **THE POST-EXECUTION VERIFICATION IS RETAINED** TO DETECT A CHANGE MADE DURING THE EXECUTION; **AND A FAILED POST-EXECUTION VERIFICATION PREVENTS THE ARTEFACT's FINALISATION AND ACCEPTANCE** |
| **3** | **THE SCHEMA ALLOWED A NULL PIN.** The runtime resolver required a pin while the bound schema permitted `null` and did not require the property | **THE SCHEMA IS VERSION 2: `the_pinned_substrate` IS **REQUIRED** AND **NOT NULLABLE**, THE PIN's OWN SHAPE IS SPECIFIED, **AND EVERY PRODUCED RECORD IS VALIDATED AGAINST THE BOUND SCHEMA WITH A REAL VALIDATOR.** **NO LEGACY SCHEMA IS CARRIED, BECAUSE A v1 RECORD COULD ONLY EXIST IF A NEXT-1 UNIT HAD RUN, **AND NO NEXT-1 UNIT HAS EVER RUN** |

**AND TWO DEFECTS THAT THE **GENUINE** FIXTURE FOUND IN THE EXISTING
MECHANISM, WHICH THE SYNTHETIC TEST HAD NEVER EXERCISED:**

* **AN EMPTY PINNED FILE WAS REPORTED AS ABSENT FROM THE PINNED COMMIT**, BECAUSE
THE EXISTENCE CHECK TESTED THE BLOB's EMPTINESS RATHER THAN GIT's EXIT CODE.
**NO BOUND FILE IN THE REAL SUBSTRATES IS EMPTY, SO IT NEVER FIRED.**
* **THE PINNED WORKTREE's "CLEAN" CHECK INCLUDED UNTRACKED FILES**, SO **THE
WORKTREE IS DIRTY THE MOMENT PYTHON WRITES `__pycache__` INTO IT** — **WHICH
WOULD HAVE REFUSED THE SECOND UNIT OF EVERY RUN. **THE CHECK NOW COVERS **THE
TRACKED CONTENT**, AND **THE UNTRACKED CASE IS NOT LEFT UNCOVERED: EVERY
LOADED MODULE UNDER THE PINNED ROOT IS VERIFIED AGAINST ITS OWN BLOB AT THE
PINNED COMMIT, SO AN UNTRACKED SHADOW WOULD NOT EXIST AT THAT COMMIT AND WOULD
BE REFUSED.**

**THE IMPLEMENTATION REQUIREMENTS I1 AND I2 ARE NOW IMPLEMENTED AND TESTED:**
**THE RUNNER (`prototypes/sir_next1_runner.py`) READS THE PINS FROM THE
MANIFEST, PREPARES OR VERIFIES THE PINNED WORKTREES, PURGES THE PREVIOUSLY
IMPORTED MODULES, **PASSES THE PINNED ROOTS TO BOTH PARAMETERISABLE FROZEN
LOADERS AT THE CALL SITE**, VERIFIES THE LOADED MODULES BEFORE THE FIRST
DISPATCH, **FAILS CLOSED ON A LIVE PATH, A SHADOW MODULE OR A MISMATCHED
FILE**, **ANCHORS EACH UNIT's IDENTITY AND RECEIPT DIGESTS IN THE HASH-CHAINED
LEDGER AT CREATION — BEFORE THE ARTEFACT IS FINALISED** — **AND REFUSES TO
FINALISE A UNIT WHOSE POST-EXECUTION VERIFICATION FAILED. **NO FROZEN SiR-ICE
BOUND FILE IS EDITED.**

### 14.4 The unresolved decisions, listed

**AS OF 2026-12-11: D1 IS **SETTLED** AT 336 UNITS WITH THE AUDIT-GATE CONDITION
BINDING; D8 IS **SUPPORTED BUT NOT APPROVED** AND REMAINS OPEN PENDING
INDEPENDENT REVIEW; **D2–D7 AND **D9** REMAIN OPEN** (D9 BEING THE E2
BEHAVIOURAL TOLERANCE, WHICH MUST BE DECLARED BEFORE THE EQUIVALENCE RE-PROOF);
AND **NEXT-1 EXECUTION REMAINS
UNAUTHORIZED** - NO GRANT EXISTS, THE PACKAGE MANIFEST LIVES UNDER
`authorization/ungranted/`, AND NOTHING IN THIS DOCUMENT AUTHORIZES A SINGLE
UNIT TO RUN.**

| ID | Decision | Status |
|---|---|---|
| **D1** | **THE UNIT COUNT AND ITS COST — **SETTLED BY THE OWNER 2026-12-11 AT **336 UNITS**.** **THE OWNER's DECISION: **336 UNITS** (§7.2a), ON THE REVIEWED RECOMMENDATION, **WITH THE BINDING CONDITION THAT THE 24-UNIT AUDIT IS A GENUINE INTEGRITY GATE (§7.2b): A MISMATCH TRIGGERS AN INCIDENT, SUSPENDS THE AFFECTED EXECUTION, AND IS NEVER ABSORBED INTO STATISTICAL VARIATION.** **THE REVIEWED RECOMMENDATION WAS **336 UNITS** (§7.2a): **THE MAIN MATRIX OF 312, WITH THE RESTART DIMENSION REMOVED ON THE MEASURED 120/120 AGREEMENT OF EVERY ENDPOINT AND RECEIPT, PLUS A 24-UNIT STRATIFIED REPRODUCIBILITY AUDIT THAT PRESERVES THE DETERMINISM EVIDENCE AT 8% OF THE REMOVED COST. THE OPTIONS ARE 312 (NO AUDIT), 336 (RECOMMENDED), OR 624 (PER-UNIT DETERMINISM EVIDENCE).** **NO SCIENTIFIC REQUIREMENT, CONDITION, ARM OR ACCEPTANCE CRITERION IS DROPPED IN ANY OF THEM, AND NONE OF THEM ADDS A PROGRAMME-WIDE CLAIM: **THE DESIGN COVERS EXACTLY THE THREE PARTS OF THE CENTRAL QUESTION - WHICH INFORMATION REACHES THE PATHWAY, WHETHER THE INTENDED SIGNAL CAUSES THE EFFECTS, AND WHETHER THE CONTROLS ISOLATE IT - AND NOTHING ELSE.** **THE LEVEL-2 GAP ITEMS ARE EXPLICITLY OUT OF SCOPE.** | 624 units at the modelled reference cost is roughly 2,360 host-hours single-worker (§7.4), which is a large scope. The owner may prefer a reduced variant. **A reduced variant is a different protocol and requires its own preregistration and review; it is not a variation the agent may choose.** | **SETTLED — 336 units, with the audit-gate condition of §7.2b binding** |
| **D2** | **The control-compliance tolerance.** The magnitude criterion's +0.10 is inherited, but the CI upper bound of +0.25 is **new** and needs sign-off. | **OPEN — reviewer's decision** |
| **D3** | **Whether the identity-dissociation mapping is regenerated per seed or fixed across the run.** The protocol requires independence of visible identity from true cue and a recorded mapping; the choice of regeneration policy is left to the implementation, provided the contingency is published. **THE ACCEPTANCE CRITERION IS NOW **OPERATIONAL** (§2, F5): **THE CONTINGENCY TABLE, THE EXACT INDEPENDENCE CONDITION, THE PERMITTED DEVIATION (ZERO), THE GENERATION AND BALANCING RULES AND THE FAIL-CLOSED BEHAVIOUR ARE ALL SPECIFIED, AND THE TEST IS A **PRE-EXECUTION RE-COMPUTATION** RATHER THAN A REPORT. **WHAT REMAINS FOR THE DECISION IS **THE MAPPING-GENERATION AND BALANCING RULE ITSELF** — **WHICH CONSTRUCTION IS USED** — **AND THAT IS THE OWNER's OR THE REVIEWER's TO FIX; **THE AGENT DOES NOT SELECT IT.** | **OPEN — **THE CRITERION IS OPERATIONAL; **THE CONSTRUCTION IS THE OWNER's OR THE REVIEWER's TO FIX BEFORE EXECUTION** |
| **D4** | **The published permutation seed** for the block order. The protocol fixes the *method*; the seed value must be published in the manifest before execution. | **OPEN — to be fixed at package build** |
| **D5** | **The exact derivation of the outcome-blind drive** (F6): cue-matched and label-blind, with the contingency published as the acceptance test. The derivation itself is an implementation choice with the criterion fixed here. **THE ACCEPTANCE CRITERION IS NOW **OPERATIONAL** (§2, F6): **THE CONTINGENCY TABLE, THE EXACT INDEPENDENCE CONDITION, THE PERMITTED DEVIATION (ZERO), THE DERIVATION's INPUT EXCLUSIONS AND THE FAIL-CLOSED BEHAVIOUR ARE ALL SPECIFIED, AND THE TEST IS A **PRE-EXECUTION RE-COMPUTATION**. **WHAT REMAINS FOR THE DECISION IS **THE EXACT DERIVATION** — **AND THAT IS THE OWNER's OR THE REVIEWER's TO FIX; **THE AGENT DOES NOT SELECT IT.** | **OPEN — **THE CRITERION IS OPERATIONAL; **THE DERIVATION IS THE OWNER's OR THE REVIEWER's TO FIX BEFORE EXECUTION** |
| **D6** | **The cost of re-running the full-length combined-tree equivalence proof** against the corrected instrument, which the owner must schedule before execution. | **OPEN — owner's scheduling decision** |
| **D7** | **Whether the NEXT-1 register entry is applied now** or folded into the NEXT-1 package rebuild. The recommendation remains to fold it in, since a rebuild is required anyway. | **OPEN — owner's decision** |
| **D9** | **THE E2 BEHAVIOURAL TOLERANCE AND THE PER-PATH PARAMETER-HASH COMPARISON PROCEDURE.** **THE SOURCE IS LOCATED AND THE MEASUREMENT BASIS IS ESTABLISHED — `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_REQUIREMENTS.md` §5, `### E2 — BEHAVIOURAL: the ALS's optimiser`, LINES 472–481, PLUS REQUIREMENT **R2** — AND THE FULL RECORD IS `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md`: **THREE NAMED ENDPOINTS (PROBE ACCURACY, THE CHANNEL's DELIVERED RATE, THE BEHAVIOURAL ADAPTATION), THE PARAMETER HASH RECORDED PER PATH, THE THREE-CLASS MISMATCH CLASSIFICATION, THE PAIRED FORM, AND THE RULE THAT THE TOLERANCE IS DECLARED **BEFORE** THE COMPARISON.** **THE NUMBER IS NOT IN THE SOURCE AND CANNOT BE DERIVED FROM THE PROGRAMME's ARTEFACTS: **E2 COMPARES THE ALS's GPU PATH AGAINST ITS CPU PATH, AND THERE IS NO GPU ALS PATH, SO THERE IS NO MEASURED DIVERGENCE DISTRIBUTION.** **THE TWO OPERATIVE ALS TOLERANCES THAT EXIST — `atol=1e-6` (EMBEDDINGS) AND `atol=1e-5` (BATCHING-EQUIVALENCE LOGITS), BOTH IN `tests/test_als_real.py` — ARE RECORDED AS **CANDIDATE ANCHORS**, NOT AS A SELECTION.** **THE AGENT HAS NOT SELECTED A VALUE AND WILL NOT.** **NOTE THE SCOPING: **NO NEXT-1 UNIT EXERCISES E2 ON THE CURRENT DESIGN**, BECAUSE THERE IS NO SECOND ALS PATH TO COMPARE; **E1 IS THE CONTRACT ON THE CRITICAL PATH** | **OPEN — the owner's or the independent reviewer's declaration, on the established basis, **BEFORE ANY E2 COMPARISON**; **IF D6's RE-PROOF IS TO COVER THE ALS's OPTIMISER, BEFORE D6** |
| **D8** | **How the substrate is pinned for NEXT-1, and where the execution runs.** **THE OWNER **SUPPORTS THE IMPLEMENTED APPROACH** - IMMUTABLE COMMITS AND PER-FILE BLOB DIGESTS, CLEARING CACHED MODULES BEFORE RESOLVING IMPORTS, CHECKING THE ACTUAL ORIGIN AND DIGEST OF THE LOADED MODULES, THE RESOLVED PATHS IN THE IDENTITY RECORD, A HARD FAILURE WHEN SUBSTRATE IDENTITY CANNOT BE ESTABLISHED, THE EIGHT AFFECTED MODULES VERIFIED AGAINST THE PINNED WORKTREE, AND THE CLOSED PACKAGE AND ITS BOUND FILES PRESERVED - **AND THE OWNER **SUPPORTS THE CALL-SITE IMPLEMENTATION RATHER THAN THE MODIFICATION OF FROZEN LOADERS.** **BUT THE OWNER's POSITION IS EXPLICIT: **A MECHANICALLY IMPLEMENTED D8 IS NOT AN INDEPENDENTLY APPROVED D8**, SO **THE DECISION REMAINS **OPEN** PENDING THE INDEPENDENT REVIEW IN §14.2.** The closed package binds the two external substrates in **different forms** — ALS by blob bytes, Icarus by CRLF checkout bytes — so at least one binding is platform-dependent. The options are: bind **both** by blob digests at a pinned commit, plus the line-ending policy and a reconstruction proof (the recommendation); or execute against a committed tree with the policy asserted per unit. **The owner chooses the pinning form; the agent does not.** **AND THE EXECUTION MUST RUN FROM A WORKTREE AT THE PINNED COMMIT, NOT FROM THE LIVE REPOSITORY, BECAUSE THE LIVE TREE IS NOW MEASURED TO CHANGE THE EXPERIMENTAL BEHAVIOUR (GATE ITEM 9) — WHETHER THE WORKTREE IS CREATED PER RUN OR ONCE PER CAMPAIGN IS AN OPERATIONAL CHOICE THE OWNER MAY DIRECT.** | **OPEN — owner's decision** |

### 14.4.1 The technical review's dispositions, and what this revision does and does not settle

**A SOURCE-LEVEL TECHNICAL REVIEW OF THE SUBMITTED PACKAGE (`350c40fe…`)
RETURNED IT FOR REVISION. **THIS REVISION IS THE RESPONSE, AND IT IS A **NEW
PACKAGE WITH A NEW IDENTITY**: **THE SUBMITTED TAG AND THE EARLIER PRESERVED
TAG ARE **UNCHANGED**, AND **THIS PACKAGE REQUIRES A FRESH REVIEW — **THE
REVIEW THAT PRODUCED THESE FINDINGS **CANNOT** BE REUSED AS THE REVIEW OF THE
REVISED PACKAGE.**

| The review's item | The disposition here |
|---|---|
| **D1 — 336 units** | **PRESERVED, UNCHANGED, WITH THE 24-UNIT AUDIT.** **AND THE WORDING IS CORRECTED (§7.2b): **THE AUDIT IS A **SAMPLED INTEGRITY GATE**, **NOT** A PROOF OF DETERMINISM FOR EVERY UNAUDITED UNIT, AND THE HISTORICAL 120/120 AGREEMENT IS EVIDENCE **ABOUT THE RECORDED ENDPOINTS AND RECEIPTS** |
| **D2 — the control-compliance CI bound** | **KEPT OPEN**, PENDING THE EXPLICIT APPROVAL OF THE NEW +0.25 UPPER CONFIDENCE-BOUND CRITERION |
| **D3 — the dissociation mapping** | **THE ACCEPTANCE CRITERION IS NOW OPERATIONAL**; **THE CONSTRUCTION REMAINS THE OWNER's OR THE REVIEWER's CHOICE** |
| **D4 — the permutation seed** | **TO BE PUBLISHED IN THE FINAL MANIFEST BEFORE EXECUTION. **IT IS NOT PUBLISHED HERE, BECAUSE PUBLISHING IT INSIDE A PACKAGE UNDER REVIEW WOULD MAKE THE REVIEW's TARGET MOVE WITH THE SEED |
| **D5 — the outcome-blind drive** | **THE ACCEPTANCE CRITERION IS NOW OPERATIONAL**; **THE DERIVATION REMAINS THE OWNER's OR THE REVIEWER's CHOICE** |
| **D6 — the combined-tree equivalence proof** | **TO BE SCHEDULED AND COMPLETED AGAINST THE FINAL ADOPTED IMPLEMENTATION, **COVERING THE ACTUAL CRITICAL-PATH E1 REQUIREMENT**. **NO ALS GPU COMPARISON IS SILENTLY INTRODUCED INTO THAT SCOPE** |
| **D7 — the register entry** | **TO BE COMPLETED AND INCLUDED IN THE FINAL PACKAGE** |
| **D8 — the substrate pinning** | **THE ARCHITECTURE IS RETAINED. **THE MECHANISM IS NOW **ENFORCED** RATHER THAN **ASSERTED** (THE THREE CRITICAL FINDINGS ARE CLOSED, §14.3.2) **AND I1 IS WIRED AND TESTED. **D8 IS **NOT** MARKED COMPLETE HERE: **IT IS NOT COMPLETE UNTIL THE INDEPENDENT REVIEW ACCEPTS IT, AND THE REVIEWER MUST CONFIRM THE ENFORCEMENT FROM THE CODE** |
| **D9 — the ALS E2 tolerance** | **KEPT OPEN. **NO TOLERANCE IS SELECTED — **NEITHER `1e-6` NOR `1e-5` NOR ANY OTHER — AND THE SOURCE RECORD IS PRESERVED. **NO NEXT-1 UNIT EXERCISES E2, NO GPU ALS PATH EXISTS, AND **IF D6 IS RESTRICTED TO THE CURRENT E1 CRITICAL PATH, **E2 NEED NOT BE ARTIFICIALLY INTRODUCED INTO THAT PROOF** |

**AND THE THREE THINGS THAT REMAIN **DISTINCT** AFTER THIS REVISION: **REVIEW
APPROVAL** (the reviewer's verdict on this new package), **IMPLEMENTATION
COMPLETION** (I1–I9: **I1 AND I2 ARE NOW IMPLEMENTED AND TESTED; **I4's
DOUBLE-PROOFS, I6's PUBLISHED SEED, I7's RE-PROOF, I8's REGISTER ENTRY AND
I9's CHECKOUT-INDEPENDENT VERIFICATION REMAIN OUTSTANDING**), **AND EXECUTION
AUTHORIZATION** (A SEPARATE GRANT NAMING THE PACKAGE DIGEST, THE PROTOCOL
DIGEST AND THE UNIT COUNT). **NO EXPERIMENT IS TO BE RUN, NO AUTHORIZATION IS
TO BE CREATED OR INFERRED, AND NOTHING IN THIS DOCUMENT AUTHORIZES A SINGLE
UNIT.**

---

## 15. Source register and traceability

| Claim in this protocol | Source |
|---|---|
| H1–H4, the falsifiers, the four cells, the phases, the frozen parameters, the endpoints, the control set, the statistics, §8's evidence requirements | `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION.md` lines 24–49, 53–95, 97–148, 167–226, 272–291 |
| G = 15 / 300 ms; the execution envelope | `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_1.md` lines 19–61, 122–151 |
| The L1 definition of the interaction; the channel and MN9_L; the cue-identity confound; the reporting rule | `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION_AMENDMENT_2.md` lines 63–124, 182–255, 259–310 |
| The SiR-ICE results quoted in §1.1 | `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json` (shared, independently verified source) |
| The shuffled arm's MN9_L exclusion | `prototypes/sir_ice_harness.py` lines 3452–3536 |
| The power analysis and the seed count | `results/sir_next1_design/NEXT1_POWER_ANALYSIS.json`; `scripts/sir_next1_power_analysis.py` |
| The equivalence contracts, the mutation-proof findings, the silent wrong-answer bug, the placement measurements | `docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md` §1.1–§1.9 |
| The F1–F7 requirements' original intent | `docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md` §2 and §6 (retained unchanged) |
| The programme state and workstream separation | `docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md`; `docs/SIR_PROGRAMME_STATUS_2026-12-11.md` |
