# Theta Orbital — Fundraising Evidence Base (Internal)

**Purpose.** To give every externally-facing claim a verified source, and to make the boundary between what SiR has demonstrated and what it has not impossible to blur under fundraising pressure.

**Status.** Internal evidence base. **No external document has been produced, sent or published from this file**, and no investor-facing material exists yet. Any external artefact built from this must cite the artefacts below and must not exceed them.

**Authoritative scientific baseline:** commit `82bf570`. **Governance:** `docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md`. **Scientific source of truth:** `docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md` and `docs/SIR_BRANCH5_LEVEL2_EVIDENCE_GAP_ASSESSMENT_2026-12-10.md`, verified by `scripts/sir_ice_verify_consolidated_reports.py`.

## 1. The position in one sentence

> **SiR is an experimental integrated architecture running on two real neural substrates, with a completed 240-unit controlled experimental campaign, demonstrated substrate-level learning-state changes, bounded retrieval-related behaviour, a quantified and published capability-gap assessment, and a dependency-ordered research programme — at Level 1 (Experimental Integration), not Level 2.**

That sentence is defensible in full. It is also the strongest sentence that is true, and it is the sentence the fundraising case should be built on.

## 2. Verified claims, with sources

Each claim is stated at the strength the evidence supports, with the artefact that supports it.

### 2.1 Real substrates and an integrated architecture

| Claim | What is actually proven | Source |
|---|---|---|
| SiR runs on **two real neural substrates** | the ALS (`artificial_cns`) is a **hybrid GNN + state-space-model** working-memory substrate (`GraphTemporalModel`: a graph neural network encoder feeding a linear SSM with a fixed-size recurrent state) — **it is not a spiking network, and must not be described as one**; the Icarus (`fly-cognition`) is a **spiking** neuronal network over the Drosophila male adult nerve-cord connectome (run-007: 40,290 neurons, 336,245 signed nonzeros, 4.00 MiB CSR), with cue population **GNG521** (bodies 15957, 16327) and readout **MN9_L** (body 10331, retrieval threshold 41.5 Hz) | `C:/Users/user/Artificial Learning System/artificial_cns/README.md` lines 3–6 and `ALS_COGNITIVE_READINESS.md` lines 11, 70; `docs/M1_ICARUS_CONTRACT_PROBE.md` line 30; `docs/M1_ICARUS_LOCATION_MAPPING_INTEGRATION.md` line 16; `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_REQUIREMENTS.md` lines 55, 119 |
| **A caution that must survive into any external artefact** | the `ds007739` **human** connectome in the repository is used only in prototype reports, **not** in the integrated SiR-ICE substrates. **Do not present it as the integrated substrate** | `HYBRID_ARCHITECTURE_REPORT.md` lines 27, 49, 147, 312–314 |
| The substrates are **real simulations, not recorded data** | every unit re-runs the substrate's own `run_trial`; the acceleration work replaced only the simulation implementation and proved bitwise identity | proof doc lines 109–111; `IN_HARNESS_EQUIVALENCE.json` |
| The integration is a **nine-stage cognitive loop** | perception, state construction, memory retrieval, reasoning, planning, action, evaluation, learning, continuity, implemented over two substrate ports | `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` line 18 |

### 2.2 The experimental programme

| Claim | What is actually proven | Source |
|---|---|---|
| **240 valid units** of a controlled experiment were completed | 96 primary (4 conditions × 12 seeds × 2 restarts) + 120 unaffected control units + 24 corrected control units, with zero failed units | `results/sir_ice_analysis/SIX_ARM_CONSOLIDATION.json` → `the_the_evidence_base`; the 127-entry ledger |
| **Six control arms and four conditions** were evaluated | `ideal_drive`, `misaligned_drive`, `pristine_restore`, `random_channel`, `shuffled_response`, `stateless_substrate`, against C0/C1/C2/C3 | `results/sir_ice_analysis/CONTROL_ARM_ANALYSIS.json` |
| The programme was **preregistered and frozen** | preregistration plus two amendments; digest-bound packages; 48/48 bound files verified; separate owner grants per phase; independent verifier with 648/648 checks on the corrective repeat | `SIR_INTEGRATED_COGNITIVE_EXPERIMENT_PREREGISTRATION*.md`; package digest `c3aef3b8…`; register D9 |
| The programme **kept an auditable record** | a 127-entry hash-chained ledger with the first 100 entries' bytes provably the prefix of the final file; superseded artefacts quarantined and identifiable rather than erased; the register reconciled into the narrative record | `results/SIR_ICE_EXECUTION_LEDGER.jsonl`; `results/sir_ice_quarantine/pristine_restore_measurement_defect_2026-12-09/`; register D9 |
| **Two defects were found, disclosed and corrected** rather than tolerated | a defective restore measurement (the arm read the learned state) and an accuracy instrument that compared against a flag instead of the expected class; both were quarantined, fixed, re-proved on the doubles, re-run under fresh authorization, and kept in the historical record | register D9; `results/sir_ice_analysis/REANALYSIS_OF_THE_COMPLETED_UNITS.json` → `the_the_three_route_proof` |
| A prior **frozen** cross-substrate transfer result exists | **E0**: ALS held-out accuracy **0.6308 ± 0.1099** (1 of 5 seeds above baseline) → **0.9846 ± 0.0427** (5 of 5), hybrid − ALS = **+0.3538**, with shuffled and random channels failing. **Boundary: the interim reserved-column route, not the documented activity port, and a single task family** | `EXPERIMENT_PROGRAMME.md` lines 15, 31–41; `Downloads/SiR Funding Requirements and Technical Investment Case (1).md` line 86 (EL-5) |
| The acceptance instrument is **mutation-tested** | re-validated on **69 records / 1,863 checks**, with **11/11 mutation proofs DETECTED** | `results/sir_ice_acceptance_revalidation/REVALIDATION.json` |
| The reporting is **independently verified** | one derived numerical source feeds both authoritative reports, and a separate verifier checks units, per-seed values, endpoint counts, required sections and the bound files | `scripts/sir_ice_derive_consolidated_metrics.py`; `scripts/sir_ice_verify_consolidated_reports.py` (PASS) |

### 2.3 Scientific results — stated at the true strength

| Result | Exact statement | Source |
|---|---|---|
| Substrate-level learning state changes | ALS state identifiers present in **24/24** C1 and C3 units; Icarus state identifiers in **24/24** C2 and C3 units | `REANALYSIS_OF_THE_COMPLETED_UNITS.json`; derived metrics → `endpoint_summary_by_cell` |
| Behavioural learning | C3's mean L1 change **+0.1337**, with **8/24** units passing L1; C2 **−0.0365** (2/24); C1 **−0.1198** (0/24) | derived metrics → `endpoint_summary_by_cell` |
| Retrieval-related behaviour | C3's corrected R3 gap against pristine restore **+0.1337**, **8/24** units passing; R1/R2 restoration and availability in **96/96** primary units | derived metrics; `TWELFTH_PRISTINE_RESTORE_REPEAT.json` |
| The joint effect | **I = +0.2899**, 95% CI **[+0.1632, +0.4149]**, exact Wilcoxon and sign-test p **0.015625**, **Holm-adjusted p 0.078125** — **positive, and not family-wise significant** | derived metrics → `primary_contrasts_on_L1.I` |
| The capability requirement | seeds above the exact test baseline: C0 **2/12**, C1 **0/12**, C2 **2/12**, C3 **5/12**, against a required **10/12** | derived metrics → `raw_P2_supporting_measurements` |
| Mechanism constraints | alignment probe **+0.3750** (p 0.0078125); ideal-drive **null**; stateless-substrate **−0.2083** (p 0.0625); corrected pristine-restore after interruption **−0.1337** (p 0.125) | derived metrics → `control_arms_reachable_block` |
| Adaptation | **not demonstrated** — C3's mean A1 **−0.4167**, 0/24 passing; A5 erasure contrast 0.0000 | derived metrics → `endpoint_summary_by_cell` |

### 2.4 Programme-level work

| Claim | What is actually proven | Source |
|---|---|---|
| Native logical inference exists and is certified | SLIC-R1: **373** in-fragment units (ProofWriter D0–D5 plus FOLIO), **301/373 = 80.7%** against a 33.5% majority rate, **373/373 independently verified certificates**, null arm at chance (**0.3324**), H1/H2/H5 passing — **bounded to the supported fragment, coordinator-owned, and not general reasoning**. Later: SLIC-R3 repeatability 1.0 with a null arm returning `Uncertain` **71/71**; SLIC-R4's shadow routes produced **no additional valid derivation** and **0 promoted shadow conclusions**; SLIC-R5's formal verdict is **`ADMISSION_UNSAFE` in all three runs** (H1 FAIL), accepted as it stands | `docs/SLIC_R1_EXECUTION_REPORT.md` lines 17–35, 63–67, 78; `docs/SLIC_R3_FINAL_REPORT.md` lines 31, 49, 70–72; `docs/SLIC_R4_FINAL_REPORT.md` lines 5, 42–43; `docs/SLIC_R5_STAGE_B2_CORRECTED_EXECUTION_REPORT.md` lines 3–4, 29, 125–136 |
| The acquisition programme is **prepared, not executed** | the G2/G3 protocol specifications exist with the status **"DESIGN ONLY — NOT AUTHORIZED FOR EXECUTION"**; nothing was executed, no freeze, no authorization | `docs/SIR_G2_G3_G2_PROTOCOL_SPECIFICATION.md` line 4; `docs/SIR_G2_G3_LIMITATIONS_REGISTER.md` line 97 |
| The programme knows what it has **not** proven | a requirement-by-requirement Branch 5 / Level 2 assessment with a smallest-decisive-experiment plan for each gap | `docs/SIR_BRANCH5_LEVEL2_EVIDENCE_GAP_ASSESSMENT_2026-12-10.md` |
| The next experiment is **specified, not vague** | NEXT-1: design, arms, acceptance criteria, stopping conditions, seed count justified by a power analysis, and the six instrument corrections required before any spend | `docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md`; `results/sir_next1_design/NEXT1_POWER_ANALYSIS.json` |

### 2.5 Engineering (see the standalone dossier; these are engineering facts, not cognitive ones)

| Claim | Source |
|---|---|
| The compiled substrate backend is **bitwise identical** to the reference through the real harness at the preregistered length, with a green path gate and a caught mutation | `docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md` §1.2 |
| Quiet-host full-length cell speedups **3.08–3.59×**; core pinning **2.28×** at five workers; the programme's single-worker model **2.61×** (192.5 h → 73.8 h) | same dossier §1.3–§1.5 |
| The host's own cost variation is **not** a trend but a 3.01× swing caused by core placement | same dossier §1.5 |

## 3. Claims that must NOT be made

| Prohibited claim | Why it is prohibited | The defensible alternative |
|---|---|---|
| "SiR has achieved Level 2" / "Level 2 achieved" / "unified cognitive prototype" | **no Branch 5 / Level 2 requirement is satisfied**; the authoritative assessment says so | "SiR is at Level 1 — Experimental Integration — and has published a quantified gap assessment for Level 2" |
| "SiR is cognitive", "conscious", "intelligent", "AGI", "human-equivalent" | no such result exists, and the programme's own preregistration forbids the inference from a positive interaction | "an experimental integrated architecture with demonstrated substrate-level learning-state changes" |
| "The interaction is statistically significant" | Holm-adjusted p is **0.078125** | "a positive interaction estimate of +0.2899 (95% CI [+0.1632, +0.4149]), unadjusted p 0.0156, not significant at the preregistered family-wise threshold" |
| "SiR learned the task" / "reliable learning" | C3 exceeded baseline in **5 of 12** seeds against a required 10/12; L1 passed in 8/24 units | "learning-state changes occurred in every enabled unit, with positive behavioural learning in a subset of joint-condition units" |
| "SiR has memory" / "general or episodic memory" | R1 is storage and is never evidence of memory; R3 concerns learned weights across a 300 ms process-boundary interruption | "retrieval-related behaviour was observed in a subset of joint-condition units, bounded to a short process-boundary gap" |
| "SiR reasons" / "general reasoning" | SLIC-R1 is bounded, coordinator-owned and fragment-limited | "a native logical-inference mechanism passed a bounded certified benchmark (80.7% vs 33.5% on 373 in-fragment units)" |
| "The controls prove the substrate drives the result" | the shuffled-response arm left MN9_L intact and **outperformed C3 by +0.2500**; the random-channel receipt cannot establish what ALS received | "the controls bound attribution in three arms and exposed an unresolved attribution problem in the content-ablation arm, which the next experiment is designed to resolve" |
| "SiR adapts" | C3 adaptation: mean −0.4167, 0/24 passing | "adaptation was tested and did not hold under the changed contingency" |
| "The programme is 7× faster" / "4× faster" | 7.00× is a pinned compiled **trial-throughput** measurement; 2.61× is a single-worker cost **model**; 3.08–3.59× are quiet-host single-arm ratios | "the same experiment, bitwise, at roughly a third of the cost on a quiet host; the concurrent-worker programme number is modelled, not measured" |
| "Self-verifying", "tamper-proof", "audit-grade" as security properties | the ledger and package provide **reproducibility and provenance**, not cryptographic security guarantees | "an append-only hash-chained ledger and digest-bound, independently verified packages" |
| "All six capability categories were demonstrated" | **Two categories were never tested** — multi-step reasoning and goal-directed planning — and this claim exists in the website overview today (see §3a) | "state changes were demonstrated in every enabled unit; reasoning and planning were not tested and are specified as open requirements" |
| "The 240-unit campaign ran on the accelerated backend, so it was 3× faster" | the artefacts record **no backend**, and 2.61× is a model | "a compiled backend is proven bitwise identical to the reference through the real harness; the measured quiet-host cell ratios are 3.08–3.59×, and the programme figure is a model" |
| "Validated trust policy" / "safe decision-making" | no trust policy has been validated; SLIC's certificate boundary is a different object | "a certificate-based trust boundary for logical judgments, with substrate-confidence trust policy still an open requirement" |
| Any figure from the superseded cost tables | they are explicitly corrected in place | use the regenerated cost model's 2.61× and the measured quiet-host ratios |

## 3a. Existing external-facing artefacts that must be reconciled BEFORE any investor use

**THE AUDIT FOUND TWO DOCUMENTS THAT ARE **ALREADY WRITTEN** FOR EXTERNAL USE AND THAT CONTRADICT THE VERIFIED RECORD. **NEITHER IS IN THE REPOSITORY - **BOTH ARE IN `C:/Users/user/Downloads/` - **AND NEITHER HAS BEEN ALTERED BY THIS WORKSTREAM, BECAUSE THEY ARE THE OWNER'S ARTEFACTS AND CHANGING THEM IS A COMMERCIAL DECISION.****

| Artefact | The stale or overclaiming statement | The correction |
|---|---|---|
| **`Downloads/Theta_Orbital_SiR_Website_Overview.md`** §4.1 | claims **"all six categories were demonstrated"** | **FALSE as it stands.** SiR-ICE did not test multi-step reasoning or goal-directed planning at all, and no cell met the ≥10/12 baseline requirement. The defensible statement is the one in §2.3 and §5 of this file: state changes 24/24 wherever enabled, behavioural learning in a subset of joint-condition units, and a **published gap assessment** for the two untested categories |
| **the same file** §5 | quotes the **pre-correction** cell speedups of **3.7–4.0×** and the programme figure of 4.01× | **Superseded.** The corrected factors are **3.71 / 1.78 / 3.97 / 2.50×**, and the programme figure is a **2.61× model**, with the measured quantities being the quiet-host 3.08–3.59× cell ratios and the 7.00× pinned aggregate throughput |
| **`Downloads/SiR Funding Requirements and Technical Investment Case (1).md`** (ID `SIR-INVESTMENT-CASE-2026-11-30-R2`) line 60 | states **"G10 = 0/240, zero units verified, awaiting the sixth grant"** | **Superseded.** The campaign is closed at **240/240**, with a 127-entry intact ledger, 48/48 bound files and package digest `c3aef3b8…`. The investment case's structure (three USD scenarios, milestone tables with falsifiable criteria, the explicit line that **funding does not guarantee Level-2 outcomes**) remains sound and is the best starting point for an updated case |

**Other funding artefacts present but NOT usable as SiR technical diligence:** the TETA/DHET 2027/28 grant documents are **an open call whose window closed on 26 November 2026**, not an award; `Downloads/CERTIFICATES PRESENT/Silinda_Grant.pdf` is a scan that still needs OCR; and the ~130 certificates in that folder are **TVET learner qualifications, not SiR technical evidence**.

**WHAT THIS WORKSTREAM DID **NOT** DO: it did not edit, move or delete any file in `Downloads/`, and it did not create any external or investor-facing artefact. **The corrections above are prepared for the owner's decision.**

## 4. Diligence gaps a serious investor will probe, with the honest answer

| Likely question | The honest answer |
|---|---|
| "Is the +0.29 interaction significant?" | No: Holm-adjusted **0.078125**. The report states this in its own summary. |
| "Your best cell beat baseline in 5 of 12 seeds — why call it learning?" | Because state changes are 24/24 and behavioural learning is real but seed-variable; the capability rule was **not** met, the report says so, and the next experiment is sized to meet or fail it decisively. |
| "Your key control did not work — isn't the positive result hollow?" | The content-ablation arm is genuinely unresolved, and that is why it is the next experiment. The three controls that did behave (alignment, ideal drive, stateless substrate) bound the explanation but cannot carry an attribution claim on their own. |
| "What happens if the next experiment fails?" | It is designed to be informative either way: a null result with the controls at baseline closes the attribution question negatively, which is worth knowing and is cheaper than the memory and reasoning work that would otherwise inherit the ambiguity. |
| "How do you know the numbers are not cherry-picked?" | Preregistration and amendments, frozen packages, an append-only ledger, an independent verifier, quarantined superseded results, and the two reports sharing one independently checked numerical source. The same discipline caught and disclosed three measurement defects — including one that would have made 24 units look valid while measuring the wrong condition. |
| "How big can this get?" | The same experiment at about a third of the cost on a quiet host; the programme-level number is modelled and must be re-measured on the next arm set. |
| "Has anyone outside your team reproduced any of this?" | **No.** The verifiers are independent in code but in-repo and same-programme, and the substrate's own roadmap notes that its evidence is self-reported with programmatic self-audit. **External replication is a funded plan, not a result** - say so plainly |
| "Which version of your substrates should I check?" | The **manifest-pinned** heads and per-file sha256 bindings, not the live repository HEADs, which have since moved. Diligence must verify against `results/sir_ice_final_package/IMPLEMENTATION_MANIFEST.json` |
| "Did your 240 units actually run on the faster code?" | **Not established.** The artefacts record no substrate backend, so no unit can be credited to the compiled path. Because that path is proven bitwise identical, this does not affect the science - but it does mean the acceleration's benefit on the campaign is not demonstrable from the evidence. NEXT-1 now carries the fix as a required receipt |
| "What is the next milestone and when?" | NEXT-1 is fully specified — design, arms, acceptance criteria, stopping conditions, power analysis, seed count. It requires the standard authorization chain (preregistration → package → independent review → separate grant → green audit) before a single unit runs. |

## 5. Safe positioning language, ready to use

- **Descriptive:** "SiR integrates a hybrid graph-neural-network + state-space-model working-memory substrate with a spiking fly-cortex substrate, built on the Drosophila connectome, in a single nine-stage cognitive loop - and has validated that integration with a 240-unit, six-arm, preregistered experimental campaign."
- **On learning:** "Where each learning mechanism was enabled, its state changed in every one of the 24 units tested; behavioural learning was positive in a subset of joint-condition units, and the campaign quantified exactly how consistent that is."
- **On retrieval:** "The campaign demonstrated retrieval-related behaviour across a process-boundary restart, in a subset of units, and established — through a corrective repeat — that this behaviour depends on the restore returning the learned state."
- **On controls:** "Six control arms bound the explanation. One of them failed to isolate the information pathway as intended; we disclosed that, and the next experiment is designed to fix it."
- **On engineering:** "A compiled substrate backend, proven bitwise identical to the reference through the real harness, with a path gate and a mutation test, makes each experiment about a third of the cost on a quiet host." **Note the qualifier: the acceleration was integrated into the live tree under its own grants, but the executed artefacts record no backend, so no unit is credited to the faster path.**
- **On the programme:** "SiR has published a requirement-by-requirement assessment of what it has not yet proven, and a dependency-ordered plan of the smallest experiments that would change that."
- **On ambition:** "The goal is not a demonstration but a trajectory with a measured baseline: 240 units of controlled evidence, a quantified capability gap, and a specified next experiment whose success criteria were fixed before any data exists."

## 6. Rules for anything external

1. Every factual sentence maps to a row in §2 and to a repository artefact and commit.
2. **No claim is made from an aspiration, a projection presented as a measurement, or a control that did not behave as intended.**
3. The Level 1 statement appears in the first paragraph of any external artefact, not in a footnote.
4. The gap assessment is **included, not withheld**: a programme that publishes its own capability gaps is more credible than one that asserts capability.
5. Any artefact that cites a number carries the same number and the same qualifier as this file.
