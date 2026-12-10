# Branch 5 Level 2 — Evidence-Gap Assessment

**Status:** programme-level assessment after SiR-ICE closure. **No experiment was executed and no authorization is requested by this document.** It identifies supporting evidence, unproven requirements and the smallest decisive next experiments. It does not reinterpret SiR-ICE as Level 2 evidence beyond its measured limits.

**Companion:** `SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md`. Both documents use `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`, so the experiment's interpretation and the programme's gaps cannot silently diverge.

## 1. Governing definition and evidence standard

### 1.1 The authoritative bar

`docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` §Branch 5, lines 70–78, names five outstanding areas:

1. general reasoning;
2. general/episodic memory—persistent memory beyond the coordinator journal;
3. replicated acquisition beyond the single characterised configuration;
4. real-substrate A–E capability outside the bounded claim regimes;
5. integrated-system evidence beyond the seeded GridFetch/GNG521 regime.

The same paragraph fixes the procedural bar: **new preregistered experiments on real substrates, each independently reviewed and separately authorized, with the audit checklist green on each package.** M1 acceptance is not Level 2.

`docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` §14.2, lines 1062–1081, restates those five and adds two explicit outstanding requirements that are also used here so they are not dropped:

6. **a validated trust policy** over substrate confidence;
7. **full-simulation-state recovery**.

The procedural requirement is assessed separately as **P**. This is the union of the Branch 5 and dossier registers, not a new Level 2 definition invented for this assessment.

One ambiguity needs an architectural decision rather than an experimental workaround: `docs/SIR_WORKSTREAM1_ICARUS_CAPABILITY_REQUIREMENTS.md` line 163 asks what persistent memory beyond the coordinator journal means when the journal is itself the persistence mechanism. The memory experiment below therefore requires an explicit division-of-labour ruling before it can be judged.

### 1.2 Three evidence statuses, never averaged into a score

- **Satisfied:** the capability itself has met its criteria on real substrates, with preregistration, independent review, separate authorization and a green audit package.
- **Supporting evidence:** a verified result bears on the requirement but is bounded, indirect, statistically insufficient or otherwise incomplete.
- **Unproven:** the requirement is not satisfied. Supporting evidence does not change this status.

There is no “five out of eight” route to Level 2 and no pooling across capabilities to make a unified-prototype claim. Acceleration and infrastructure are programme-feasibility evidence only.

## 2. Requirement-by-requirement assessment

| ID | Requirement | Existing supporting evidence | SiR-ICE contribution | Current status and precise gap |
|---|---|---|---|---|
| **R1** | **General reasoning** | SLIC-R1 reports 373 in-fragment units, 301/373 = **80.7%** against a 33.5% majority rate, with certificate, trust-boundary and resource criteria passing (`docs/SLIC_R1_EXECUTION_REPORT.md` §§1–5). This supports bounded, coordinator-owned logical inference. R4 later found no additional valid derivation from the two shadow routes; R5's formal verdict remains `ADMISSION_UNSAFE` | **None.** SiR-ICE contains no logical-inference, compositional-reasoning or planning task | **Unproven.** The SLIC evidence is bounded to its supported fragment and coordinator-owned mechanism. General reasoning across richer semantics, held-out task families and substrate participation remains absent |
| **R2** | **General and episodic memory beyond the coordinator journal** | V6 supports content-sensitive read-back within its checkpoint, codebook and configuration; `docs/R2_SCIENTIFIC_INTERPRETATION.md` lines 36–37 explicitly says this is not general-purpose persistent memory | **Direct but narrow:** R1/R2 restoration and availability in 96/96 primary units; C3 R3 mean gap **+0.1337**, **8/24** passing. This is learned-weight retention over a 300 ms process-boundary interruption, not episodic memory | **Unproven.** No cross-session, content-addressable episodic store, long-horizon retention or second-task transfer beyond the coordinator journal is demonstrated. The journal/persistence architectural ruling is also unresolved |
| **R3** | **Replicated acquisition beyond one characterised configuration** | Prior characterised acquisitions and failures motivate the prepared G2/G3 protocols. Those protocols are designed but not executed (`docs/SIR_G2_G3_LIMITATIONS_REGISTER.md` line 97) | **Direct within-regime replication:** Icarus state changed in **24/24 C2** and **24/24 C3** units. Behaviour was much less reliable: C2 L1 mean **−0.0365**, **2/24** passing; C3 **+0.1337**, **8/24** passing; C3 exceeded baseline in only **5/12 seeds** | **Unproven.** This is repeated state change and seed-variable behaviour in the same characterised cue/dose regime, not replicated acquisition beyond that configuration. L_C/L_D failure mechanisms and a predictive acquisition criterion remain open |
| **R4** | **Real-substrate A–E outside bounded claim regimes** | The M1 six-category battery provides bounded demonstrations on real substrates; `docs/M1_VERIFIER_CONTRACT.md` §3 names the categories | **Direct for some categories inside the regime:** learning/adaptation, continuity/recovery and coordination are exercised. **Not tested:** multi-step reasoning and goal-directed planning. Adaptation fails in C3 | **Unproven.** There is no full A–E demonstration outside the characterised GNG521/GNG491 channel, task and readout regime. Population-coded identity, task-scale coverage and reasoning/planning remain missing |
| **R5** | **Integrated-system evidence beyond seeded GridFetch/GNG521** | SiR-ICE is a genuine integrated experiment on a cue–outcome task with both real substrates and a four-cell design | **Direct within-regime integration:** L1-based `I = +0.2899`, CI **[+0.1632, +0.4149]**, Wilcoxon/sign p = **0.015625**, Holm p = **0.078125**; positive but not family-wise significant. Six controls constrain attribution, with the shuffled-control limitation preserved | **Unproven beyond the regime and not established statistically within it.** The task form differs from GridFetch, but the experiment remains inside the characterised GNG521/GNG491 substrate/channel and ALS graph family. No general beyond-regime claim follows |
| **R6** | **A validated trust policy** | SLIC certificates provide a trust boundary for logical judgments; V6 margin separation is bounded to one observed corruption, not universal confidence (`docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` lines 926–928, 1078) | **Mostly negative/diagnostic:** `random_channel`'s receipt records pre-replacement rates and cannot establish what ALS received. The shuffled control leaves MN9_L intact and outperforms C3 by **+0.2500**, so it does not ablate the decisive signal | **Unproven.** There is no validated policy for when substrate confidence, channel content or restored state may influence action. SLIC's certificate boundary does not validate neural-substrate confidence |
| **R7** | **Full-simulation-state recovery** | Existing restoration and checkpoint work supplies partial continuity evidence | **Direct but explicitly bounded:** R1/R2 restoration and availability in 96/96 primary units, with subset R3 functional retention. The preregistration excludes mid-episode interruption; ALS recurrent state resets per episode, and segmented Icarus stepping is not spike-equivalent | **Unproven.** Full simulator state—including recurrent state, membrane/trace state, RNG and optimiser state—has not been restored and shown equivalent to an uninterrupted trajectory at mid-episode positions |
| **P** | **Preregistered, independently reviewed, separately authorized experiments with green audit packages** | SiR-ICE has a frozen preregistration and amendments, filed grants, 240 valid units, a 127-entry intact ledger, 48/48 bound files and package digest `c3aef3b8…`; the corrected repeat passed 648/648 verifier checks | **Direct process evidence.** It demonstrates that the programme can execute and close a controlled real-substrate experiment with quarantine and provenance preserved | **Process demonstrated for SiR-ICE, not Level 2.** This satisfies no capability requirement by itself and cannot substitute for independent evidence on R1–R7 |

### Bottom line

**No Level 2 requirement is fully satisfied.** SiR-ICE supplies supporting evidence for R2, R3, R5 and R7, no reasoning evidence for R1, only bounded category evidence for R4, diagnostic limitations for R6, and strong process evidence for P. **Level 2 remains unachieved.**

## 3. What SiR-ICE changes—and what it does not

SiR-ICE changes the programme in four useful ways:

1. **It supplies real within-regime evidence rather than another architectural assertion.** State changes are replicated, some joint-condition units learn and retain functional weight state, alignment matters, and ideal drive shows no headroom in this configuration.
2. **It narrows the next scientific questions.** The interaction is positive but not family-wise significant; C3 exceeds baseline in only 5/12 seeds; adaptation fails; and the current shuffled control does not remove the decisive MN9_L signal.
3. **It exposes measurement work that must precede stronger claims.** The primary L1/P2 discrepancy is resolved by analysis-only recomputation. The channel-attribution and delivered-receipt problems require new experiments, not reinterpretation.
4. **It proves experimental discipline at programme scale.** Quarantined defects remain identifiable, corrected evidence is distinguishable from originals, and the authorization package closes with no execution authority.

It does **not** change the programme's maturity to Level 2, does not establish general learning or integrated cognition, and does not make the six categories generic. Its acceleration results are likewise engineering evidence, not capability evidence.

## 4. Smallest decisive experiments required

These are **designs only**. None is authorized, and none may reuse SiR-ICE's exhausted G10 scope. Each requires its own preregistration, independent review, fresh digest-bound authorization and green audit package. Sample sizes below are starting points for power justification, not permission to reuse a number because it was used before.

### NEXT-1 — Channel-content attribution without the measured shortcuts

**Addresses:** R5, R6; also a prerequisite for interpreting SiR-ICE's H1–H3.

**Question:** does the intact learned substrate response causally contribute to joint performance when the consumer's full visible content is ablated and cue identity no longer predicts the label?

**Smallest sufficient design:**

- Build a new task stream in which cue identity does **not** perfectly predict the outcome within a phase, while preserving the balanced test baseline.
- Retain the four learning cells and the matched seed/restart structure, but add a **full consumer-visible channel ablation**. Where MN9_L is part of the consumer's evidence, it must be included in the ablation rather than exempted as “the measurement.”
- Record the **actual delivered channel after every substitution**, not the substrate's pre-substitution rates. Include intact, full-shuffle and scale-matched-noise arms, plus learned-state reset and ideal/misaligned drive.
- Predeclare that the shuffled and noise controls must sit at baseline and that the run is not an attribution success if they do not.

**Evidence that would be decisive:** delivered-channel receipts verify each intervention; the ablations behave as preregistered; C3's contribution survives the full-content controls; and the interaction meets the frozen statistical criteria without the cue-identity shortcut. A null or reversed result would be equally informative and would bound the integration claim.

### NEXT-2 — Execute the already-designed G2/G3 acquisition programme

**Addresses:** R3, and dependencies for R4.

**Question:** which cue populations acquire reliably across doses and held-out configurations, and can that regime be predicted rather than merely observed?

**Smallest sufficient design:** authorize the existing G2/G3 specifications rather than inventing a new protocol. The G2 protocol already names this Level 2 bar item and requires independent review and separate authorization (`SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md` lines 6 and 206). Keep all four location cues, including L_C/L_D failures, the frozen doses, candidate-definition test, per-repetition evidence requirements and held-out G3 evaluation.

**Evidence that would be decisive:** preregistered per-cell acquisition outcomes with exact intervals, all six evidence items per repetition, the DEV results reproduced before interpretation, and a held-out verdict on the acquisition boundary. `NOT-PREDICTIVE (BOUNDED)` is a valid scientific result, not a failure to be edited away.

### NEXT-3 — Persistent episodic memory beyond the journal

**Addresses:** R2.

**Question:** can the integrated system store a specific episode with content and provenance, leave the process, perform intervening work, and later retrieve and use that episode without replaying the coordinator journal?

**Smallest sufficient design:**

1. First obtain the architectural ruling on what “beyond the coordinator journal” means and which component owns the store.
2. Install several unique episodes with distinguishable content and provenance; terminate the process; run an intervening task; start a fresh session after a materially longer interval than SiR-ICE's 300 ms gap.
3. Require content-level recall and use in a subsequent decision, not merely matching weight hashes.
4. Include wrong-donor, overwritten, shuffled-content and no-journal-replay controls, plus a stateless control and a second cue set to test transfer.

**Evidence that would be decisive:** correct content and provenance return across fresh sessions and intervening tasks, causal use in behaviour, and controls that eliminate journal replay and generic state restoration as explanations.

### NEXT-4 — Reasoning generalization with independent certificates

**Addresses:** R1.

**Question:** does the native SLIC capability generalise beyond its currently supported fragment and task forms, and can its conclusions be independently checked?

**Smallest sufficient design:** keep the inference mechanism fixed for the first test. Evaluate a preregistered held-out battery containing new ProofWriter structures and the FOLIO semantic classes previously outside SLIC-1, with independent certificate verification, label-blindness checks, null controls and per-stratum accuracy. Any required semantic extension is a separately frozen implementation stage before the experiment.

**Evidence that would be decisive:** above-baseline performance across every preregistered stratum, independently valid certificates, correct `Uncertain`/`Conflict` behaviour where appropriate, and no external prover or language model in the SiR inference path. A coordinator-owned success is evidence for R1's system-level reasoning, not evidence that ALS or Icarus learned to reason.

### NEXT-5 — Validate the trust policy under corruption

**Addresses:** R6, and the safety of every later integrated claim.

**Question:** can the system decide when substrate confidence, channel content and restored state are allowed to influence action?

**Smallest sufficient design:** a frozen corruption battery covering donor substitution, partial decoding, ambiguous-but-plausible states, distribution shift, channel noise, restore defects and post-substitution receipt mismatch. The trust policy must be written before the battery runs and must expose safe refusal as an outcome.

**Evidence that would be decisive:** calibrated acceptance/rejection across corruption classes, safe refusal on unvalidated confidence, preserved accuracy on clean input, and no action whose only support is an invalid receipt or an unvalidated state.

### NEXT-6 — Full-state, mid-episode recovery

**Addresses:** R7.

**Question:** does a stopped-and-restored run reproduce an uninterrupted run from positions inside an episode, not merely restore learned weights at a boundary?

**Smallest sufficient design:** an implementation stage must first make the full execution state resumable—ALS recurrent and optimiser state, Icarus membrane/trace state, RNG and coordinator state. Then compare uninterrupted against stopped/restored runs at several mid-episode positions, using the same task stream.

**Evidence that would be decisive:** identical next-step outputs and full remaining trajectories, not just matching parameter hashes. If segmented stepping is not spike-equivalent, that is a reported negative result and R7 remains open.

### NEXT-7 — One out-of-regime integrated capability evaluation

**Addresses:** R4 and R5 jointly, and only after the earlier dependencies are under control.

**Question:** can one end-to-end task on real substrates demonstrate memory, reasoning, planning, adaptation and continuity outside the seeded GridFetch/GNG521 regime?

**Smallest sufficient design:** one new task family and a held-out cue population with a validated readout path, using the six M1 categories as the evaluation structure. Require every category to be measured, including the two SiR-ICE did not test, and require a preregistered full-system advantage over the strongest single-substrate/control condition.

**Evidence that would be decisive:** all six capabilities demonstrated in the same integrated task, with the acceptance criteria and controls frozen in advance and the audit checklist green. This is deliberately **last**, not the next cheap experiment: doing it before channel, acquisition, memory, reasoning and trust are resolved would produce another unattributable result.

## 5. Recommended order and dependencies

| Order | Work | Why it belongs there |
|---|---|---|
| **0 — complete** | L1-based primary recomputation and disclosure | Analysis-only; supplied with this assessment. No new execution |
| **1** | **NEXT-1 channel attribution** | The current shuffled control does not ablate MN9_L and outperforms C3, so stronger integration claims would otherwise rest on an unresolved instrument question |
| **2** | **NEXT-2 G2/G3 acquisition** | The design already exists and directly tests replicated acquisition and the acquisition boundary |
| **3** | **NEXT-3 memory** and **NEXT-4 reasoning** | Separate missing capabilities; neither should be inferred from the other's bounded evidence |
| **4** | **NEXT-5 trust** and **NEXT-6 recovery** | A unified prototype must not act on unvalidated confidence or claim continuity it has not demonstrated |
| **5** | **NEXT-7 out-of-regime integration** | Only after the component measurements are attributable; otherwise the result cannot be assigned to a mechanism |

This order minimizes the chance of spending a large integrated run on a known measurement confound. It does not imply that success on any subset is enough for Level 2.

## 6. Evidence required to justify progression toward Level 2

Progression requires all of the following, not merely a larger unit count:

- **R1:** independently certifiable reasoning that generalises beyond the present supported fragment and task forms.
- **R2:** persistent, content-specific episodic memory across fresh sessions and intervening tasks, beyond journal replay.
- **R3:** replicated acquisition beyond the current configuration, including the failed-cue boundary and held-out evaluation.
- **R4:** real-substrate A–E capability outside the bounded claim regimes, including reasoning and planning rather than only learning and continuity.
- **R5:** an integrated advantage beyond GridFetch/GNG521 with valid full-content controls and the preregistered statistical criteria met.
- **R6:** a validated trust policy under a preregistered corruption battery.
- **R7:** full mid-episode execution-state recovery equivalent to uninterrupted execution.
- **P:** each package preregistered, independently reviewed, separately authorized and green on the audit checklist.

Until those exist, the correct programme statement is:

> **SiR remains at Level 1 — Experimental Integration. SiR-ICE strengthens the evidence base and identifies the next decisive measurements; it does not establish Level 2 — Unified Cognitive Prototype.**

## 7. Acceleration is not a Level 2 contribution

The compiled backend's full-length, in-harness equivalence is an engineering result: bitwise-identical artefacts, a working path gate and a caught mutation. Quiet-host full-length speedups are **3.08–3.59×** by cell; performance-core placement is **2.28×** at five workers. These results can make NEXT-1 through NEXT-7 affordable. They supply **no** reasoning, memory, acquisition, generalization, trust or recovery evidence and must not appear in the satisfaction column for any requirement.

Sources: `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` §§7.2.1, 4.7 and 5.7; `SIR_ICE_PERFORMANCE_CORE_PLACEMENT_2026-12-04.md` §§2 and 5.

## 8. Source register

- **Level 2 definitions:** `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` lines 70–78; `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` lines 1062–1081; `docs/SIR_RESEARCH_DOSSIER_ROADMAP.md` §§1–3.
- **Persistence ambiguity:** `docs/SIR_WORKSTREAM1_ICARUS_CAPABILITY_REQUIREMENTS.md` line 163.
- **Reasoning evidence:** `docs/SLIC_R1_EXECUTION_REPORT.md` §§1–5 and §§9–10; `docs/R2_SCIENTIFIC_INTERPRETATION.md` lines 34–50; `docs/SLIC_R4_FINAL_REPORT.md`; `docs/SLIC_R5_STAGE_B2_CORRECTED_EXECUTION_REPORT.md` §6.
- **Memory evidence:** `docs/R2_SCIENTIFIC_INTERPRETATION.md` lines 36–37; `results/sir_ice_analysis/REANALYSIS_OF_THE_COMPLETED_UNITS.json`; `results/sir_ice_analysis/TWELFTH_PRISTINE_RESTORE_REPEAT.json`.
- **Acquisition evidence and protocol:** `docs/SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md` lines 6 and 206; `docs/SIR_G2_G3_LIMITATIONS_REGISTER.md` line 97; `docs/SIR_G2_G3_GAP_TRACEABILITY.md` §§1, 4 and 7.
- **Integrated SiR-ICE evidence:** `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`, `CONTROL_ARM_ANALYSIS.json`, `SIX_ARM_CONSOLIDATION.json`, and the companion scientific interpretation.
- **Trust:** `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` lines 926–928 and 1078; the shuffled-control and `random_channel` limitations in the companion report.
- **Recovery:** preregistration lines 75 and 121–122; `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` line 1079.
