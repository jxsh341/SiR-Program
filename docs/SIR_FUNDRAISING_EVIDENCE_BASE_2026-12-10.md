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
| SiR runs on **two real neural substrates** | a spiking artificial CNS (ALS, `artificial_cns`, 40,290-node, 336,245-nonzero weight matrix) and a fly-cortex model (Icarus, `fly-cognition`, GNG521 cue pathway with MN9_L readout) | `results/sir_ice_optimisations/O1_O2_EQUIVALENCE.json`; `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` lines 471–472; the substrate records in every `cell_run.json` |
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
| Native logical inference exists and is certified | SLIC-R1: **373** in-fragment units, **301/373 = 80.7%** against a 33.5% majority rate, with certificate, trust-boundary and resource criteria passing — **bounded, coordinator-owned, and not general reasoning** | `docs/SLIC_R1_EXECUTION_REPORT.md` §§1–5; `docs/R2_SCIENTIFIC_INTERPRETATION.md` lines 36–50 |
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
| "Validated trust policy" / "safe decision-making" | no trust policy has been validated; SLIC's certificate boundary is a different object | "a certificate-based trust boundary for logical judgments, with substrate-confidence trust policy still an open requirement" |
| Any figure from the superseded cost tables | they are explicitly corrected in place | use the regenerated cost model's 2.61× and the measured quiet-host ratios |

## 4. Diligence gaps a serious investor will probe, with the honest answer

| Likely question | The honest answer |
|---|---|
| "Is the +0.29 interaction significant?" | No: Holm-adjusted **0.078125**. The report states this in its own summary. |
| "Your best cell beat baseline in 5 of 12 seeds — why call it learning?" | Because state changes are 24/24 and behavioural learning is real but seed-variable; the capability rule was **not** met, the report says so, and the next experiment is sized to meet or fail it decisively. |
| "Your key control did not work — isn't the positive result hollow?" | The content-ablation arm is genuinely unresolved, and that is why it is the next experiment. The three controls that did behave (alignment, ideal drive, stateless substrate) bound the explanation but cannot carry an attribution claim on their own. |
| "What happens if the next experiment fails?" | It is designed to be informative either way: a null result with the controls at baseline closes the attribution question negatively, which is worth knowing and is cheaper than the memory and reasoning work that would otherwise inherit the ambiguity. |
| "How do you know the numbers are not cherry-picked?" | Preregistration and amendments, frozen packages, an append-only ledger, an independent verifier, quarantined superseded results, and the two reports sharing one independently checked numerical source. The same discipline caught and disclosed three measurement defects — including one that would have made 24 units look valid while measuring the wrong condition. |
| "How big can this get?" | The same experiment at about a third of the cost on a quiet host; the programme-level number is modelled and must be re-measured on the next arm set. |
| "What is the next milestone and when?" | NEXT-1 is fully specified — design, arms, acceptance criteria, stopping conditions, power analysis, seed count. It requires the standard authorization chain (preregistration → package → independent review → separate grant → green audit) before a single unit runs. |

## 5. Safe positioning language, ready to use

- **Descriptive:** "SiR integrates a spiking artificial nervous system with a fly-cortex model in a single nine-stage cognitive loop, and has validated that integration with a 240-unit, six-arm, preregistered experimental campaign."
- **On learning:** "Where each learning mechanism was enabled, its state changed in every one of the 24 units tested; behavioural learning was positive in a subset of joint-condition units, and the campaign quantified exactly how consistent that is."
- **On retrieval:** "The campaign demonstrated retrieval-related behaviour across a process-boundary restart, in a subset of units, and established — through a corrective repeat — that this behaviour depends on the restore returning the learned state."
- **On controls:** "Six control arms bound the explanation. One of them failed to isolate the information pathway as intended; we disclosed that, and the next experiment is designed to fix it."
- **On engineering:** "A compiled substrate backend, proven bitwise identical to the reference through the real harness, with a path gate and a mutation test, makes each experiment about a third of the cost on a quiet host."
- **On the programme:** "SiR has published a requirement-by-requirement assessment of what it has not yet proven, and a dependency-ordered plan of the smallest experiments that would change that."
- **On ambition:** "The goal is not a demonstration but a trajectory with a measured baseline: 240 units of controlled evidence, a quantified capability gap, and a specified next experiment whose success criteria were fixed before any data exists."

## 6. Rules for anything external

1. Every factual sentence maps to a row in §2 and to a repository artefact and commit.
2. **No claim is made from an aspiration, a projection presented as a measurement, or a control that did not behave as intended.**
3. The Level 1 statement appears in the first paragraph of any external artefact, not in a footnote.
4. The gap assessment is **included, not withheld**: a programme that publishes its own capability gaps is more credible than one that asserts capability.
5. Any artefact that cites a number carries the same number and the same qualifier as this file.
