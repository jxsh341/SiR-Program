# SiR — Hybrid Integration Programme

> **STATUS (2026-12-12) — SiR IS AT LEVEL 1 (EXPERIMENTAL INTEGRATION). NO LEVEL 2 / BRANCH 5 REQUIREMENT IS SATISFIED.**
> **A PREREGISTERED DECISIVE EXPERIMENT (NEXT-1, 336 UNITS) IS FROZEN, SUBMITTED AND AWAITING INDEPENDENT EXTERNAL HUMAN REVIEW. NO NEXT-1 UNIT HAS BEEN RUN. NO EXECUTION IS AUTHORIZED.**
> **THE SUBMITTED REVIEW IDENTITY IS `350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33` (TAG `next1-prereg-submitted`).**
> **THIS README IS A NAVIGATIONAL SUMMARY, NOT A SCIENTIFIC RECORD. THE GOVERNING RECORDS ARE LISTED IN §11, AND EVERY NUMBER BELOW IS SOURCED.**

**Repository:** `C:/Users/user/SIR program` · **774 commits, 2026-11-04 → 2026-12-12** · **2,487 tracked files** (1,067 under `results/`, 709 under `prototypes/`, 282 documents under `docs/`) · one author.

---

## Contents

1. [What this repository is](#1-what-this-repository-is)
2. [Current position](#2-current-position-one-page)
3. [What has been done](#3-what-has-been-done--the-programme-timeline)
4. [Results — the good](#4-results--the-good)
5. [Results — the honest limits and the failures](#5-results--the-honest-limits-the-failures-and-the-open-questions)
6. [Summary](#6-summary)
7. [How promising is this?](#7-how-promising-is-this--an-honest-assessment)
8. [Current status and what happens next](#8-current-status-and-what-happens-next)
9. [Repository layout](#9-repository-layout)
10. [Reproducing the evidence](#10-reproducing-the-evidence)
11. [The governing records](#11-the-governing-records)
12. [Ground rules for working in this repository](#12-ground-rules-for-anyone-working-in-this-repository)
13. [Provenance of this README](#13-provenance-of-this-readme)

---

## 1. What this repository is

### 1.1 The question

SiR is an experimental research programme investigating whether a **unified cognitive architecture** — a coordinator that owns goals, planning, evaluation and continuity, driving specialised learning substrates behind versioned, auditable interfaces — can produce integrated cognitive behaviour in a controlled, machine-verifiable task, with every claim traceable to a preregistered experiment.

The programme's central organising question is deliberately *not* "can a neural learning system learn?" but:

> **What happens when independently developed learning and biological-substrate components are brought together within one coordinated cognitive architecture?**

Its ambition is to bring learning and adaptation, memory formation and retention, multi-step reasoning, goal representation, planning and action selection, perception, cross-session continuity, self-monitoring, failure recognition and recovery into one coordinated architecture. The scientific interest is claimed to lie in the **integration**: that a system whose learning substrate, memory substrate and coordinator each carry their own evidence can produce behaviour no single component produces — and that the integration can be made auditable enough that a reader can attribute each part of the behaviour to the component that produced it. *(Source: `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` §§1–2.)*

### 1.2 The three codebases

SiR is the **coordinator** of a three-codebase system. It owns none of the learning mechanisms; it owns the loop.

| | The component | The repository | Owns | Does **not** own |
|---|---|---|---|---|
| **A** | **Artificial Learning System (ALS)** | `Artificial Learning System/artificial_cns` | internal-state maintenance and manipulation, state inspection/restoration, adaptive learning across episodes | persistent memory, goals, reward-driven action selection, planning, reasoning |
| **B** | **Project Icarus** | `fly-cognition` | learned associative memory: cue-triggered retrieval, selective/graded erasure, hash-verified learned-state checkpointing | episodic memory, goals, multi-step reasoning, full simulation-state recovery |
| **C** | **Hybrid Integration Prototype / SiR** | **this repository** | the cognitive loop: goals, planning, reasoning, evaluation, journal, continuity, environment, experiment orchestration, evidence collection | substrate learning mechanisms, substrate weights, substrate internal state |

**The ALS and Icarus repositories are unmodified by the Hybrid programme.** SiR reaches them only through versioned ports; it never overwrites substrate state.

The information flow is deliberately constrained:

```
environment (authoritative scorer)
      │ observe / act
      ▼
coordinator ── nine cognitive stages ──► planning, evaluation, journal, persistence
      │
      ├── WorkingMemoryPort ──► ALS    (read + state inspection; ALS state is
      │                                  labelled authoritative_for_progress = False)
      ├── AssociativeMemoryPort ──► Icarus (allowlist: acquire_location, retrieve_location,
      │                                  present_cue read-only, probe, blank_trials)
      └── persistence (coordinator journal + checkpoint store)
```

Five properties are deliberate safeguards, not incidental details:

- **The environment is the authoritative scorer.** The coordinator only ever sees `observe()`; ground truth is never exposed to it.
- **The ALS and Icarus have no direct channel.** All exchange passes through the coordinator, keeping state ownership unambiguous.
- **The ALS's progress signal is a correlate, not a cause.** It decodes 8/8 but is causally used in only 2/8, so ALS state is explicitly labelled non-authoritative for progress. This is a preserved negative result from an internal audit, not an oversight.
- **Failure is bounded.** At most 3 replans and 3 consecutive failures, then stop-and-report.
- **Learning is verified by probe before being claimed.** The coordinator never trusts an update signal; it re-measures.

### 1.3 The nine cognitive stages

1. **Perception** — a raw observation becomes an interpreted, versioned observation record.
2. **State construction** — observation, retrieved memories and objective combine into the situation model, with ALS state contributing.
3. **Memory retrieval** — the coordinator queries Icarus (read-only) and the persistence layer, producing a retrieval record with provenance IDs.
4. **Reasoning / multi-step processing** — an explicit dependent-step processor over environment state.
5. **Planning** — search over the *known* environment transition model.
6. **Action** — the plan head executes; an Icarus association may act as a learned reaction.
7. **Evaluation** — expected versus observed outcome against ground truth.
8. **Learning and adaptation** — Icarus local plasticity on task-relevant associations, ALS episode adaptation; the coordinator **verifies** that learning occurred.
9. **Continuity** — checkpoint at an action boundary; resume in a new process.

Feedback loops are explicit and bounded: evaluation → planning (≤ 3 replans), learning → memory (only after a verified change), failure detection → state construction (≤ 3 consecutive failures → stop-and-report). Every loop iteration writes to the hash-chained journal. *(Sources: the dossier §§3.2–3.3; `docs/M1_VERIFIER_CONTRACT.md`.)*

### 1.4 The substrate–architecture distinction

The computer provides the **operational body**: process isolation, memory, sensors and actuators, deterministic environments, file systems, hash functions, process control. SiR provides the **cognitive architecture**: what is remembered, what is attended to, how goals are formed, how plans are built and revised, how failures are recognised, how evidence about one's own state is gathered, and how behaviour changes as a result.

This distinction is load-bearing for honesty, and it is the reason this README separates engineering results from scientific ones throughout. **Nearly every strong statement available today concerns the *substrate* or the *coordinator*; comparatively few concern the *integrated system as a cognitive system*.**

### 1.5 What SiR is not

- It is **not** a transformer-centric construction, and **no comparison against a conventional architecture has been run**. The differentiation is architectural, not performance-demonstrated.
- It is **not** a Level 2 system: no general reasoning, general or episodic memory beyond the coordinator journal, replicated acquisition beyond the characterised configuration, real-substrate A–E outside the bounded regimes, integrated evidence beyond the characterised task, a validated trust policy, or full mid-episode state recovery.
- It is **not** a general learning-capability demonstration. The preregistered integrated effect was **not established** by the completed experiment (§5.1).
- It has **never been reproduced by any party outside this programme** (§5.9).

---

## 2. Current position (one page)

| | |
|---|---|
| **Programme level** | **Level 1 — Experimental Integration.** No Branch 5 / Level 2 requirement is satisfied. |
| **The closed experiment** | **SiR-ICE: 240/240 units closed.** Valid evidence = **240 units** = 96 primary + 120 unaffected controls + 24 corrected controls. The original 24 defective units are **quarantined, not erased**. |
| **The ledger** | **127 entries, chain intact**; the first 100 entries' bytes are provably the prefix of the final file. |
| **The register** | unchanged since the D9 reconciliation; **48/48 bound files verify**; package digest `c3aef3b8…`. |
| **The authorisation** | **exhausted.** The package carries **no execution authority**. The NEXT-1 manifest lives under `authorization/ungranted/`. |
| **The decisive experiment** | **NEXT-1 is preregistered, instrumented and frozen — and is awaiting independent external human review.** 336 units. |
| **The decisions** | **D1 settled at 336** (the owner's decision, 2026-12-11, with an audit-gate condition binding). **D2–D9 remain open** and require explicit dispositions from the independent reviewer. |
| **The implementation** | **I1–I9 remain outstanding.** The package is **not execution-ready**, and no review closes them. |
| **The root cause of the campaign's integrity break** | **The SiR repository's own unpinned coupling**: `scripts/m1_repeatability.py` inserts the live external repository into `sys.path` at import time, and **41 such hard-coded external-path references exist across the repository** — so SiR code was bound to a moving external head with no version pinning. |

---

## 3. What has been done — the programme timeline

### 3.1 Phase A/B/C — integration architecture and the M1 loop

- **Phase A** established the initial integration architecture and the boundary discipline inherited by everything since: the substrate repositories are never modified, and all exchange goes through versioned, allowlisted ports.
- **Phase B** delivered Stage 1 and Stage 2 — the verification contract and the reference-substrate matrix, with **six enforced rules** and **four confounds that had to be removed**.
- **Phase C** is Stage 3, the long central arc of the programme, documented as v1 → v6. Every version was frozen, audited and reviewed; several were returned.

### 3.2 Stage 3 v1–v5.1 — the M1 matrix, including its failures

| The stage | What it was |
|---|---|
| **v1** | the first frozen real-substrate matrix — **historical negative evidence** |
| **v2** | the execution framework |
| **v3** | **a refused execution** — the gate refused to run |
| **v4** | targeted restore validation, and two findings |
| **v5** | **an implementation failure that must not be read as a scientific result** |
| **v5.1** | the cycle that produced a real scientific result, and its own audit |
| **v6** | the successor experimental programme (SiR-ICE, below) |

**V5.1's own audit found that its A4 specificity control never ran and that its acquisition phase never encoded** (defects F10, F11). **The original causal interpretations were withdrawn by decision D1; the observations were retained.** The programme's own dossier calls that narrowing, together with the mutation-proofing of the analysis path, **the programme's strongest methodological result** — and this README agrees with that assessment (§4.7).

### 3.3 The acceleration tool — engineering, deliberately kept separate from the science

A compiled CPU backend was built for the Icarus substrate's time-stepped simulation that produces **bitwise-identical** output to the SciPy reference. It exists to make the decisive experiments affordable; it contributes to no endpoint and no capability judgement. Its full evidence is in `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` (55 KB) and `..._ENGINEERING_EVIDENCE_2026-12-10.md`. Headline figures are in §4.6; the corrections it absorbed are in §5.7.

### 3.4 SiR-ICE — the closed 240-unit experiment

The controlled integrated-cognition experiment: four cells (C0 neither substrate learns, C1 ALS only, C2 Icarus only, C3 both), four phases (P1 acquisition, P2 cue-only probe, P3 episode-boundary interruption, P4 changed contingency), six paired control arms, 12 seeds, 2 restarts averaged within seed, 60 sequences per cell-run split 24 train / 12 validation / 24 test, a 300 ms unstimulated retention interval implemented as checkpoint → terminate → fresh-process restore, and a fixed configuration digest.

The scope is **closed**: 240/240 units, G10 exhausted and refusing. A measurement defect in the `pristine_restore` arm was found, the arm was **re-executed under a corrective repeat**, the original 24 units were **quarantined and excluded rather than erased**, and the corrected arm now measures the intended unlearned intervention.

### 3.5 NEXT-1 — the preregistered decisive experiment

| | |
|---|---|
| **Units** | **336** = 312 in the main matrix (192 arm + 96 core + 24 dissociation floor) **+ 24-unit stratified reproducibility audit** |
| **Design** | **13 cell-conditions** (4 intact cells + 8 C3 arms + 1 C1 floor), **24 seeds**, **1 restart** |
| **Why the restart dimension was removed** | **On the measured evidence that all 120 historical restart pairs are bit-identical on every endpoint and on the receipts** — a second run contributed no information to any preregistered contrast while doubling the cost. The determinism it implied is now a **stated rule**, verified by the 24-unit stratified audit, whose mismatch is an **incident that suspends the affected execution and is never absorbed into statistical variation**. |
| **Cost** | **1,274.1 reference host-hours single-worker** (53.1 days) → **503.8 compiled single-worker hours** (21.0 days) |
| **Power** | **n = 24 seeds recommended** under the frozen analysis plan; the frozen capability rule is ≥ 10/12 seeds above the exact test baseline in C3, scaled by the same ratio if n changes |
| **The frozen statistics** | primary = exact Wilcoxon signed-rank over per-seed L1 differences; cross-check = exact sign test; multiplicity = **Holm over the family of five**; α = 0.05; statistics taken from the analyser's own exact functions |
| **The deterministic rule** | a unit's output is a deterministic function of (cell-condition, seed, pinned substrate, pinned code); all randomness is seeded from the unit seed |
| **Status** | **preregistered, instrumented, verified, submitted — awaiting independent external human review** |

### 3.6 The review and correction cycle

The package was subjected to **two cold reviews by agents with no prior context on the build**. Both returned it for revision. The second found **four MAJOR defects**, each independently verified and then fixed:

1. **Incorrect audit allocation arithmetic** — the audit's charged size did not add up to the 24 units the design declares.
2. **An invalid D8 identity-record schema** — every D8-bearing identity record violated the bound schema, while the verifier only checked key presence.
3. **Incomplete enforcement of substrate pinning** — a demonstrated purge bug, an unenumerated-file gap, a dirty-worktree reuse gap, context managers that claimed a verification they did not perform, and an optional pin.
4. **A bound checklist still reviewing the superseded 624-unit design.**

**A cold pass by the same model is a second pair of eyes, not an independent review.** The corrected package was preserved as an immutable tag and submitted, and the external human review is now the only outstanding review step.

---

## 4. Results — the good

### 4.1 The coordinator is a working, auditable cognitive loop

Nine stages implemented over two substrate ports, with owner-labelled state, a hash-chained journal, atomic persistence, bounded feedback loops and stop-and-report failure behaviour. On the reference substrate the matrix A–E passes with discriminating negative controls, and an **impossible task scores 5/5 `GOAL_UNREACHABLE` against a same-seed reachable control** — i.e. the system can recognise that a goal is unreachable rather than thrashing. *(Dossier §1.)*

### 4.2 The coordinator genuinely uses the ALS read-back

**This is the single strongest experimental result in the programme.** In V5.1 the ALS read-back was measured as *decision-relevant*:

- **A1 (intact ALS): 8/8 completed. A2 (ALS disabled): 0/8.**
- Exact McNemar **p = 0.0078125** (b = 8, c = 0) — **the minimum attainable two-sided p at n = 8**.
- The ALS's own held-out decoder is **448/448** on location accuracy.

In other words, removing the ALS's contribution removes the behaviour, and the statistic is at the floor of what eight paired trials can produce. This is the clearest demonstration in the programme that the coordinator is a *consumer* of substrate state rather than a bystander. *(Dossier §1; `docs/M1_STAGE3_V51_EXECUTION_REPORT.md`.)*

### 4.3 Associative learning through the connector is real and repeatable in a bounded regime

The 16-cell M1 window grid shows learning demonstrated **0/8** under the substrate's default leg-1 window (the control) and **8/8** under the cue-gated leg-2 arm, with the **five other capabilities 8/8 in both windows**, **0 limit violations** and **0 not-evaluated capabilities**.

Crucially, the mechanism is **measured, not inferred**: leg-2 edges into the readout go from 0 to 2 (`L_C`) and to 5 (`L_D`), every measured edge pre-existed, and **the acquired cue retrieves at 98–131 Hz while every other location cue retrieves at 0.0 Hz**. The selective retrieval is the evidence, not merely the outcome. *(Dossier §1.)*

### 4.4 The scientific result: a positive interaction estimate, a supported alignment prediction

From the closed 240-unit set, on the preregistered L1 basis:

> **I = +0.2899**, 95% bootstrap CI **[+0.1632, +0.4149]**, exact Wilcoxon and sign-test **p = 0.015625**, **Holm-adjusted p = 0.078125** over the family of five.

The point estimate **exceeds the frozen 0.10 minimum effect** and **its confidence interval excludes zero**. The alignment probe is separately positive: **aligned C3 exceeded misaligned drive by +0.3750, p = 0.0078125**, with the ideal-drive arm flat — so the alignment prediction is supported and there is no measured headroom in that configuration. The `C3−C1` contrast is also favourable: **+0.2535**, CI [+0.1250, +0.3785].

**The qualification travels with the number, always:** the interaction is **not family-wise significant at 0.05** (Holm 0.078125), and **H1 is therefore not established**. This is *not* a claim of no effect — it is a positive but statistically insufficient result under the frozen criterion. *(Source: `docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md` §1, §4.2, §6.)*

### 4.5 Learning-state changes and bounded retention are robust

| What | The result |
|---|---|
| **State change occurred** | ALS optimiser/state identifiers present in **24/24** C1 and C3 units; Icarus weight-state identifiers present in **24/24** C2 and C3 units. A4 shows state changed in **24/24** learning-enabled units. |
| **Restoration (R1)** | **24/24 in every cell** — the checkpoint path completed and the restored identity verified. |
| **State availability (R2)** | **24/24 in every cell** (96/96 primary units). |
| **Functional retention (R3)** | In C3, the corrected gap against pristine restore is **+0.1337**, with **8/24** units meeting both R3 conditions. The corrected repeat's after-interruption accuracy is **≈ 0.5747** against **0.7083** for plain C3. |
| **Cross-validation** | The corrected arm's after-interruption probe equals plain C3's within-unit after-pristine-restore probe in **24/24** units — because both read the unlearned state. |

The defensible statement is therefore **"learning mechanisms changed state, with positive behavioural learning in a subset of joint-condition units"** — *not* "the integrated system learned reliably". **R1 is storage and is never evidence of memory**; R3 concerns learned weights across a short process-boundary gap, and is not evidence of working memory, persistent episodic memory, or full simulator-state recovery. *(Sources: the consolidated interpretation §§5, 7; `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`.)*

### 4.6 Engineering: a bitwise-exact acceleration with large gains

The compiled CPU backend is **bitwise identical** to the SciPy reference, which is what makes its use defensible at all — no tolerance, no statistical argument, equality.

| The measurement | The result |
|---|---|
| **The feasibility probe** | **40,290 of 40,290 rows bitwise identical** |
| **The per-spike row read** | 0.2211 ms → 0.0014 ms (**158.5×**), byte-identical on every row |
| **The elementwise LIF step** | **4.81×**, bitwise identical |
| **The fused whole-trial backend** | spike counts, spike times and final voltage all bitwise identical; **2.98×–9.41×** by spike density |
| **The learning-path proof (the decisive one)** | **PASS** — the weight hash identical after every trial of a stateful sequence, with the same **336,245 nonzeros**; **4.84×** on the whole trial |
| **Quiet-host full-length speedups** | C0 **3.59×**, C1 **3.28×**, C2 **3.32×**, C3 **3.08×**, with interleaved reference/compiled arms |
| **Performance-core placement** | **2.28×** aggregate gain at five workers (1.4902 → 3.4046 trials/s); the reference trial is **3.95×** slower on an efficiency core |
| **Programme-level projection** | **2.61×** single-worker on the regenerated cost model |
| **The GPU** | **not needed** — the historical plan's GPU backend was conditional on a bandwidth-bound matvec, and the measurement that killed it is that **there is no matvec in the loop**. The biggest single win was removing a 315 KiB dense materialisation from the per-spike path. |

The most useful single engineering result is therefore not a speedup figure but the **observation that the host, not the code, was the dominant cost term**: the per-call substrate cost moved 1,305 ms → 3,928 ms → back to 1,305 ms, a 3.01× swing matching the 3.08× core-class ratio. The workers had been running on the efficiency cores. Pinning to the performance cores is a larger lever than the compiled backend, and it is free.

*(Sources: `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` §§3–5, 7; `SIR_ICE_PERFORMANCE_CORE_PLACEMENT_2026-12-04.md`; `SIR_ICE_REGENERATED_COST_MODEL.md`.)*

### 4.7 The evidence discipline — arguably the programme's most valuable result

This is where the programme is strongest, and the strength is unusual for an experimental programme of this size:

- **The evidence pipeline preserves defects rather than hiding them.** The 24 defective `pristine_restore` units are quarantined on disk and excluded from the evidence; the corrected repeat cross-validates exactly.
- **The ledger is verifiable.** 127 entries with an intact chain, and the first 100 entries' bytes provably the prefix of the final file. The ledger-reconciliation assertion was fixed in isolation **with a mutation proof that the new assertion catches a write**.
- **Two authoritative reports derive from one shared, independently verified numerical source** (`scripts/sir_ice_verify_consolidated_reports.py`: PASS), so the science and the programme assessment cannot drift apart.
- **The analyser's statistics are mutation-proofed**, and the fast exact-Wilcoxon implementation used in the power analysis was checked against the 2ⁿ reference enumeration on 300 vectors with **maximum absolute difference 0.0**.
- **The programme's own audits found the programme's own errors.** V5.1's audit found a control that never ran and an acquisition phase that never encoded, and the causal claims were withdrawn. Two cold reviews found **four MAJOR defects that the package's own verifier passed cleanly** — which is why the independent review requirement exists and why the reviewer's verification instrument now *performs* the comparison rather than describing it (§10).
- **Everything is frozen, hashed and taggable.** The submitted package is an immutable git tag whose protocol digest can be recomputed by hand in one command (§10.2).

### 4.8 The next experiment is now affordable and correctly sized

This is a concrete, checkable advance over the previous state of the programme:

- The cost of the decisive experiment is **known to the hour**: 336 units, 53.1 reference-host-days or 21.0 compiled single-worker days, with a further aggregate gain available from core pinning.
- The **restart dimension was removed on measured evidence** rather than on convenience, halving the cost with no loss of information to any preregistered contrast.
- The **power analysis shows the earlier experiment was underpowered by construction**: at 12 seeds the exact sign-test floor is 0.000488, and **at least 8 non-zero same-direction seeds are required before a contrast can survive the worst-case Holm rank** — so an effect whose consistency is only 7 of 12 seeds (the shape SiR-ICE actually showed) **could not have reached family-wise significance at n = 12 at all**. The design was fixed for n = 24 from that analysis, not from the observed effect size.
- The **audit is a genuine integrity gate**: a mismatch triggers an incident, suspends the affected execution, and is never absorbed into statistical variation.

---

## 5. Results — the honest limits, the failures, and the open questions

### 5.1 The preregistered integrated effect is NOT established

The preregistered hypothesis H1 required the interaction's CI to exclude zero **and** a Holm-adjusted p below 0.05 **and** an estimate ≥ 0.10 **and** a positive alignment probe. The first, third and fourth hold; **the second does not (Holm p = 0.078125)**. **No contrast in the family of five is family-wise significant at 0.05.**

The full family:

| Contrast | Mean | 95% bootstrap CI | Wilcoxon p | Sign p | Holm p | Minimum met |
|---|---:|---:|---:|---:|---:|---|
| `C1−C0` | −0.1198 | [−0.2448, +0.0000] | 0.250000 | 0.250000 | 0.500000 | yes |
| `C2−C0` | −0.0365 | [−0.1615, +0.0885] | 1.000000 | 1.000000 | 1.000000 | no |
| `C3−C1` | +0.2535 | [+0.1250, +0.3785] | 0.015625 | 0.015625 | 0.078125 | yes |
| `C3−C2` | +0.1701 | [+0.0451, +0.2951] | 0.062500 | 0.062500 | 0.187500 | yes |
| **`I`** | **+0.2899** | **[+0.1632, +0.4149]** | **0.015625** | **0.015625** | **0.078125** | yes |

The exact falsifier (CI spans zero **and** effect below minimum) was **not** met either. The result is **positive but insufficient**, and the programme records it as such. **H3 is also not established for either substrate alone** — `C1−C0` and `C2−C0` are both negative, and the required independent per-substrate behavioural effects are absent.

### 5.2 The capability rule fails in every cell

The preregistered capability requirement is ≥ 10 of 12 seeds above the exact test baseline (0.5) in C3.

| Cell | Mean raw P2 accuracy | Seeds above baseline | Required |
|---|---:|---:|---:|
| C0 | 0.5833 | 2/12 | 10/12 |
| C1 | 0.4583 | **0/12** | 10/12 |
| C2 | 0.5417 | 2/12 | 10/12 |
| C3 | 0.7083 | **5/12** | 10/12 |

**Every cell fails the requirement.** C3 is the best cell and it reaches 5 of 12.

### 5.3 Behavioural learning is seed-variable

State change is robust; behaviour is not. C3's mean L1 change is **+0.1337** with **8/24** units passing L1; C2 passes **2/24**; **C1 passes 0/24**. The full preregistered learning assertion (L1, L2/L3, L4 and L5 jointly) is **not established** — the L5 non-learning contrast passes only in C3, and the corrected per-unit endpoint block carries no standalone L4 result, so no L4 pass is invented from the removal controls.

### 5.4 Adaptation failed — an open failure, not a footnote

| Cell | Mean A1 change | A1 pass | A4 state changed | Mean A5 erasure contrast | A5 pass |
|---|---:|---:|---:|---:|---:|
| C0 | −0.1667 | 0/24 | 0/24 | +0.0000 | 0/24 |
| C1 | +0.0417 | 2/24 | 24/24 | +0.0000 | 0/24 |
| C2 | −0.0833 | 2/24 | 24/24 | +0.0000 | 0/24 |
| **C3** | **−0.4167** | **0/24** | 24/24 | **+0.0000** | 0/24 |

Under the changed contingency, C3 performance **fell substantially** and no C3 unit met A1. The erased-versus-intact contrast was **zero in every cell**, so these records demonstrate no behavioural advantage from selective erasure. State changed in every learning-enabled unit — **state change is not adaptation**. H4 was explicitly a prediction rather than a pass criterion, and its predicted asymmetry is not confirmed.

### 5.5 Attribution is unresolved, and one control is invalid

This is the most consequential limitation, and it is load-bearing:

- **`shuffled_response` outperformed C3 by +0.2500** (p 0.03125) instead of sitting at baseline. Its implementation permutes the cue/sugar/bitter columns but **explicitly excludes MN9_L** — and at the cue-only probe, MN9_L's presence is the *only* cue-specific substrate signal. The arm therefore leaves the decisive signal available to the consumer and **does not ablate it**. Consequently the arm's advantage is **not** evidence that response-content integrity is necessary, it does **not** satisfy the preregistration's requirement that the shuffled and random controls sit at baseline, and **C3's result cannot be credited to intact learned response content on the strength of this arm.** A corrected content-ablation experiment requires a new preregistration and a fresh authorisation.
- **`random_channel` is not significantly different from C3** (p 0.6875), and **its receipt records rates before noise replacement** — it is the wrong measurement for the question "what did the ALS receive?", so it cannot establish what ALS received.
- **`stateless_substrate` is −0.2083 versus C3** (p 0.0625) — the direction is consistent with a learned-state contribution, but it is **not significant at 0.05**.
- **`pristine_restore` is −0.1337 on the reachable-block reading** (p 0.125) — directionally consistent with learned-state dependence, not statistically established.
- **`ideal_drive` is flat** (0.0000) — no measured headroom in this configuration; this does not prove optimality beyond this task and channel.

### 5.6 The earlier design was underpowered by construction

SiR-ICE used 12 seeds. At n = 12 the exact sign-test floor is **0.000488**, and **at least 8 non-zero same-direction seeds** are needed before a contrast can survive the worst-case Holm rank. The observed consistency (7 of 12 seeds) was therefore *shape-wise incapable* of reaching family-wise significance. This is a statement about **design adequacy, not about the hypothesis** — and it is exactly the gap NEXT-1's power analysis was written to close (n = 24, chosen from the M1 regime rather than from the observed effect).

### 5.7 The known engineering debts, and the corrections the acceleration work absorbed

- **41 hard-coded external-path references** across the repository, of which `scripts/m1_repeatability.py` inserting the live external repository into `sys.path` at import time was the root cause of the campaign's integrity break.
- **The live Icarus tree has advanced past the pinned commit.** Against the live tree, **eight test modules no longer collect and thirteen further substrate tests fail**, and the receipts, fingerprints, channel behaviour and pass-through measurements all differ. **The frozen evidence is unaffected** (the pinned commit reproduces every bound digest and every artefact), but **no experiment may run against the live substrate tree.** This is the reason D8 exists.
- **Seven pre-existing test failures** predated the programme's own work; **21 modules are now affected** by the substrate's move, not by any SiR-ICE or NEXT-1 work. The per-test classification fixed a masked failure: two pre-existing failures had been failing with an `ImportError` instead of their own assertions, because `scripts/v6_executor.py` also reached into the live tree; it is now parameterised and both fail with their original reason.
- The acceleration work **corrected its own headline** more than once, and the corrections are preserved rather than edited away: the programme-level ratio fell from **4.01× to 2.61×** on the regenerated cost model; a **6.67×** figure was explicitly marked **WRONG** (it compares two arms from different contexts and overstates the speedup by **38%**) and replaced by the same-context **4.84×**; the first learning-path measurement was **invalid and thrown away** because the two arms ran sequentially while the host's own load doubled; the compiled plasticity, though bitwise identical, was measured to be **0.2× — slower** than the reference, and is reported as such; and the **158.5×** per-spike figure is never multiplied into the trial's arithmetic.

### 5.8 Defects found by review and corrected

The four MAJOR defects of §3.6 were all fixed and re-verified, and the submitted package carries a manifest that records the corrections, including the explicit statement that **none of the instrument changes has yet been made** on the live path. The resulting implementation requirements are **I1–I9**, and they remain outstanding:

| # | The requirement | State |
|---|---|---|
| **I1** | the execution path is wired to the pin — the harness calls the pinned loaders with the pinned root and the guard's verification, so the pin is enforced *in the execution*, not merely available in the library | not done |
| **I2** | each unit's identity record and receipt digests are appended to the hash-chained run ledger **at creation**, before the artefact is finalised | not done |
| **I3** | the hard-coded live-path injection in `scripts/m1_repeatability.py` is replaced | not done |
| **I4** | every F1–F7 correction is **proved on the doubles** before any real unit is run | not done |
| **I5** | the audit's allocation is fixed in the package before any unit runs | the allocation is written out and sums to exactly 24; the gate is in the protocol |
| **I6** | D4's permutation seed is published in the manifest before execution | not done |
| **I7** | D6's full-length combined-tree equivalence re-proof passes, with the path gate green and the mutation caught | not done |
| **I8** | the register entry (D7) is applied | not done |
| **I9** | the verification is re-expressed in a checkout-independent form | not done |

**There is also a verification limitation that is now documented rather than hidden.** In a **fresh checkout** of the submitted tag, the package's own verifier reports **28 failures**. A reviewer-runnable procedure classifies every one of them **from evidence** — comparing each failing file's working-tree bytes against the blob at the reviewed commit — and the verdict is **0 genuine package defects and 28 environment-dependent**: 26 SiR-ICE bound files and `scripts/m1_repeatability.py` differ from the reviewed commit **only in line endings** (`git ls-files --eol` reports `i/lf w/crlf attr/text eol=lf` in the main tree; a fresh checkout materialises LF from the same blob), and the 28th is the scope-inventory check, whose 240 historical `cell_run.json` artefacts **are not in git at all** (240 on disk, 1 tracked path, 0 in any checkout). **Neither category is waived**: these are failures of the verification instrument in a clean checkout, and the reviewer decides whether to accept them, to require a package correction (which would require a new identity and a new review), or to require a different verification basis.

### 5.9 What no one outside the programme has verified

- **No external party has reproduced any SiR result.** The verifiers are independent in code but in-repo.
- **Which backend any of the 240 SiR-ICE units ran is not recorded** in the artefacts. The compiled path is proven bitwise identical, so the science is unaffected — but **the campaign-wide acceleration benefit is not demonstrable from the evidence**.
- **The independent review of NEXT-1 is outstanding**, and the two cold agent reviews that have happened **do not substitute for it**.

### 5.10 The open decisions

**D1 is settled at 336 units** (the owner's decision of 2026-12-11, on the measured restart-identity evidence, with the audit-gate condition binding). **D2–D9 remain open** and require explicit dispositions from the independent reviewer:

| | The decision | State |
|---|---|---|
| **D2** | the control-compliance CI bound (the magnitude criterion's +0.10 is inherited; the CI upper bound of +0.25 is new) | open |
| **D3** | the identity-dissociation mapping policy (regenerated per seed, or fixed across the run) | open |
| **D4** | the published permutation seed for the block order | open |
| **D5** | the outcome-blind drive derivation (F6) | open |
| **D6** | the combined-tree equivalence re-proof — its cost and scheduling | open |
| **D7** | the register entry — applied now, or folded into the rebuild | open |
| **D8** | the substrate pinning | implemented and verified; **approval outstanding** |
| **D9** | the E2 behavioural tolerance and the per-path parameter-hash comparison procedure | source and measurement basis established; **the numeric value is not, and has not been selected** |

**On D9 specifically:** the source requirement names **three** behavioural endpoints (probe accuracy, the channel's delivered rate, the behavioural adaptation) and the parameter hash is **recorded, not tolerated**. **No GPU ALS path has been built or executed**, so there is **no measured CPU-versus-GPU divergence distribution** and **no tolerance can be derived from the programme's artefacts**. The two operative ALS tolerances that exist (`atol=1e-6` for embeddings, `atol=1e-5` for batching-equivalence logits) are recorded as **candidate anchors, not a selection**, and neither is E2's comparison. **The current NEXT-1 design does not exercise E2 at all** — E1 is the contract on the critical path — so **D9 must be resolved before any future D6 scope that includes the ALS optimiser**.

---

## 6. Summary

**What was built:** a nine-stage coordinator that drives two independently developed substrates (a learned-state system and a connectome-derived spiking associative memory) through versioned ports, with a hash-chained journal, bounded feedback, and a preregistration-and-freeze discipline applied to every claim; a bitwise-exact compiled backend that makes the decisive experiments affordable; a closed 240-unit integrated experiment with six paired control arms; and a frozen, instrumented, costed and power-analysed 336-unit successor experiment submitted for external review.

**What the evidence supports:** the coordinator is a working, auditable loop that **genuinely uses** the ALS read-back (8/8 versus 0/8, exact McNemar p at the floor of 0.0078125); associative learning through the connector is **repeatable in a bounded regime (8/8 versus 0/8 control)** with a **measured edge-level mechanism** (acquired cue 98–131 Hz, every other location cue 0.0 Hz); both substrates change state in **24/24** units wherever enabled; restoration and state availability hold in **96/96** primary units, with functional retention across a 300 ms process-boundary restart in **8/24** joint-condition units; the integrated interaction has a **positive point estimate (+0.2899) with a CI excluding zero** and a **supported alignment prediction (+0.3750, p 0.0078125)**; and the acceleration is **bitwise-exact** with 3.1–3.6× quiet-host gains plus a larger, free core-pinning lever.

**What the evidence does not support:** the preregistered integrated effect (**Holm p = 0.078125 — not family-wise significant**); the capability rule (**every cell fails it**; C3 reaches 5/12 seeds, not 10/12); reliable integrated learning (**8/24 in the best cell, 0/24 in ALS-only**); adaptation (**C3 A1 −0.4167, 0/24; the erasure contrast is 0.0000 everywhere**); attribution of the joint result to intact response content (**the content control does not ablate MN9_L and outperforms the joint condition**); general reasoning, planning, episodic memory, full-state recovery, or any Level 2 requirement; and **any external reproduction**.

**The one-sentence summary:** *the architecture is feasible and its evidence discipline is genuinely strong, the engineering leverage is real and exact, the science is promising but not yet established, and the programme has correctly converted its own insufficiency into a better-designed, better-costed, honestly-powered next experiment rather than a stronger claim.*

---

## 7. How promising is this? — an honest assessment

### 7.1 What is genuinely promising

**The methodological infrastructure is the strongest asset.** Most programmes at this stage cannot say what they have. This one can: it can name the defect in its own control arm, quarantine the affected units instead of deleting them, withdraw its own causal claims while keeping the observations, catch four major packaging defects that its own verifier passed cleanly, correct its own headline speedup from 4.01× to 2.61×, and record which of its own figures are wrong. **A programme that reliably catches its own errors is a programme whose next result can be believed if it is positive.** That property is rarer, and more valuable, than any single number in §4.

**There are two genuine, replicated positive results, and they are the right two.** The ALS read-back result (8/8 vs 0/8, p at the attainable floor) establishes that the coordinator is a real consumer of substrate state. The cue-gated associative-learning result (8/8 vs 0/8, with the retrieval mechanism measured at the synapse and not merely inferred) establishes that learning through the connector is real in a bounded regime. **Neither is a weak version of a strong claim: both are exact, bounded and replicated.** They are also the two results that a sceptical reviewer would attack first if they were not sound — which is a good sign that they were tested hard.

**The integration question has a positive answer with a correct caveat, not a null.** A +0.2899 interaction estimate with a CI excluding zero, a +0.3750 alignment effect at p = 0.0078125, and a mechanistic constraint from the six control arms is a materially better position than "no effect". It is also a position with a *known* weakness — one invalid control — and the programme has already identified the experiment that would fix it.

**The economics of the next step are solved.** 336 units at 21 compiled single-worker days, with a further aggregate gain available from core pinning and a proven bitwise-exact fast path, makes the decisive experiment genuinely affordable. **A well-powered decisive experiment that costs three weeks is a far better position than a cheap ambiguous one.**

**The power analysis changed the programme's standing.** Demonstrating that n = 12 *could not* have produced family-wise significance converts the previous result from "a failure" into "a design finding", and it means the next experiment is a fair test rather than a re-run.

### 7.2 What is not yet established

**The headline scientific claim is not established, and the gap is specific.** H1 requires Holm p < 0.05; the observed value is 0.078125. The gap is one Holm rank, and that is worth stating plainly: it is a *small* gap statistically and a *large* gap scientifically, because the claim at issue is the programme's central one. **Any summary of this project that drops the Holm adjustment is a misrepresentation of the programme's own conclusion.**

**The capability rule fails everywhere, and the best cell is less than half-way.** 5/12 seeds against a 10/12 requirement, in the condition that matters most, is not a near miss — it is a clear indication that behavioural learning in this regime is **seed-variable** rather than reliable. The per-seed table shows the mechanism plainly: C3's L1 change is either 0.0000 or ±0.5000 for 11 of 12 seeds, with one seed at −0.3958. **This is a fragile, thresholdy regime, and a fragile regime is a poor foundation for a general claim** — it is, however, exactly what the next experiment's seed count was chosen to address.

**Adaptation failed outright.** A1 went *negative* in the joint condition and the erasure contrast was exactly zero everywhere. **This is the one result that is unambiguously negative rather than ambiguous**, and the programme's own interpretation — "an open failure, not a footnote" — is the right one.

**Attribution is not merely incomplete; one arm is invalid.** The shuffled-response arm leaves the only cue-specific signal intact and beats the joint condition by +0.2500. Until a corrected ablation exists, **no claim about information content or about what the joint condition learned is safe.** This is the single most important thing the next experiment must fix.

**The external validity is essentially nil.** One task, one channel, one task regime, one substrate pair, one host, one author, no external reproduction, and a live substrate tree that has already moved out from under the code once. **The result is a real measurement in a narrow room.** The programme is honest about this, and honesty about narrowness is not the same as breadth.

### 7.3 The realistic risks

| The risk | How it would bite | The mitigation already in place |
|---|---|---|
| **The next experiment lands another positive-but-insufficient result** | Holm p lands between 0.05 and 0.078 again, and the programme has spent a further three weeks and a year of narrative | **n = 24 was chosen from the M1 regime precisely to avoid this.** The audit gate is an integrity gate, not an outcome gate. A null is a legitimate, publishable outcome of a well-powered test. |
| **The corrected content ablation still does not support attribution** | The joint effect remains uninterpretable, and the next step is another preregistration | The defect is **understood at the code level** (the MN9_L exclusion), so the correction is a specification change, not an open research question. |
| **The substrate moves again** | The package must be re-pinned and re-reviewed before anything runs | D8's per-file blob binding, the pin guard's purge and per-module digest checks, and the refusal of dirty-worktree reuse. **This is now a solved mechanism awaiting an approval decision and the wiring of I1–I3.** |
| **The acceleration's value is over-claimed** | A cost model is mistaken for a measurement | **Every artefact is required to name the backend that produced it** — which is precisely the gap that made the 240-unit campaign's acceleration benefit undemonstrable, and which the NEXT-1 instrumentation fixes. |
| **The evidence discipline erodes under delivery pressure** | A deadline produces a quiet waiver somewhere | The freeze-and-tag discipline, the quarantined defects, the mutation proofs and the independent review requirement are all *structural* rather than *personal*. **The two cold reviews that found four major defects are the evidence that the structural controls work.** |

### 7.4 What would change the assessment

**Upward:** an external reviewer confirming the submitted identity and the D1–D9 dispositions, followed by a completed NEXT-1 run showing (i) a family-wise significant interaction, (ii) the capability rule met in C3, (iii) a corrected content ablation that supports attribution, and (iv) the 24-unit reproducibility audit passing with zero mismatches. **That combination would move the programme from Level 1 towards a defensible Level 2 claim on one specific, bounded capability** — not a general one.

**Downward:** a family-wise significant *null* on the interaction at n = 24 with the capability rule still unmet; or evidence that the alignment effect is an artefact of the cue-identity shortcut rather than of channel leverage; or a further substrate move that invalidates the pin approach; or any external party failing to reproduce the 240-unit result.

**Notably, neither direction requires new architecture.** The decisive experiment is designed, instrumented and affordable. **What the programme lacks is not capability or compute — it is an independent verdict and a completed, correctly-pinned execution.**

### 7.5 The verdict

**The programme is promising; the claim is not yet made.** The most defensible reading of the evidence is: *a coordinator-driven architecture integrating two real learning substrates produces measurable, bounded, seed-variable learning-state and retention phenomena on real substrates, with a positive joint-interaction estimate and a supported alignment prediction, and the programme has built the infrastructure and the discipline to test the central question decisively — at a known cost, with an honestly powered design.* **That is a respectable and unusual position.** It is **not** yet evidence of a unified cognitive system, and the programme's own documents never say that it is.

**The honest risk profile is that the next experiment is more likely to refine the picture than to settle it**, because the effect sizes and seed consistencies observed so far are near the boundary of what 24 seeds can resolve — and because the capability rule, the attribution defect and the adaptation failure are each independently sufficient to block a general claim. **But a well-powered experiment that can return a clean, bounded, publishable result — positive or null — is exactly what a programme at this stage should have built**, and most programmes in the same position have neither.

---

## 8. Current status and what happens next

**The immediate next step is external human review of the exact submitted identity** `350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33` (tag `next1-prereg-submitted`), by someone who neither built the package nor participated as a subagent.

The reviewer is asked to assess: **the 28 environment-dependent failures and their evidence**; **the actual sufficiency of the D8 pinning mechanism**; **D2–D9, with explicit dispositions**; **the outstanding I1–I9 implementation requirements**; and **whether the package is suitable for eventual execution once those requirements are completed**.

**Three things must stay distinct, and the programme keeps them distinct:**

1. **Review approval** — the reviewer's verdict. It approves a *design*, not a run.
2. **Implementation completion** — I1–I9: the pin wiring, the ledger anchoring, the live-path replacement, the F1–F7 proofs on the doubles, D4's permutation seed, D6's re-proof, the register entry, and the checkout-independent re-expression of the verification. **No review closes these.**
3. **Execution authorization** — a **separate grant** naming the package digest, the protocol digest and the unit count. **The exhausted SiR-ICE scope is not reopened by the preregistration, and a review verdict is not a grant.**

**Any correction to the package requires a new identity and a new review.** The package under review is not edited in place.

---

## 9. Repository layout

### 9.1 The directories

| The path | What it holds |
|---|---|
| `docs/` | **282 tracked documents** (286 files on disk) — the authoritative records, the preregistrations, the reviews, the audit trails, the programme status, the decision register (404 KB) and the comprehensive research dossier (207 KB) |
| `results/` | **1,067 tracked files** — the evidence: per-unit artefacts, the consolidated analysis, the derived metrics, the quarantine of the defective units, the NEXT-1 design artefacts |
| `prototypes/` | **709 tracked files** — the harnesses, analysers, workers, execution gates, ledgers, verifiers and the substrate-pinning and execution-identity prototypes |
| `scripts/` | **91 tracked files** — the build, verification, handover, cost-model and analysis scripts, including the reviewer's checkout-independent verification procedure |
| `tests/` | **69 tracked files** — including the three permitted integrity test files for the NEXT-1 package |
| `src/` | **64 tracked files** — the substrate integration (`src/integration/als_real.py`, `src/integration/icarus_real.py`) |
| `authorization/` | **54 tracked files** — the authorisation records, including `authorization/ungranted/sir_next1_preregistration_manifest.json`, which **carries no execution authority** |
| `audit/` | **78 tracked files** — the audit chain and its reports |
| `requirements/` | **7 tracked files** — the pinned external requirements, with versions and commits |
| `provenance/` | **4 tracked files** — provenance records |
| `tools/` | **7 tracked files** — the acceleration tool |
| `ds007739-main/` | **27 tracked files** — the processed connectome/dMRI artefacts (the ~1.2 GB of raw imaging is deliberately untracked; only the artefacts the experiments read are tracked) |
| `notes/`, `tools/`, `logs/` | working notes, tooling, and runtime logs (logs are untracked) |

### 9.2 The tracked-versus-on-disk reality

The working tree is much larger than the history, and this matters for anyone reproducing the work:

| | On disk | In git |
|---|---:|---:|
| `results/` | **1,203.5 MB** (6,867 entries) | 1,067 tracked files |
| `ds007739-main/` | **1,232.5 MB** | 27 tracked files (the processed artefacts only) |
| `.venvs/` | **526.0 MB** | untracked by design |

**The 240 historical `cell_run.json` artefacts are among the untracked results** — they exist in the main tree but **not in any fresh checkout**, which is exactly why one of the 28 fresh-checkout failures is the scope-inventory check (§5.8). **A reviewer working in a fresh checkout will not have them**, and the procedure in §10 reports that explicitly rather than silently skipping the check.

### 9.3 The tooling

`scripts/` contains the scripts that regenerate every headline number in this README: the package verifier, the reviewer handover checker, the consolidated-metrics derivation, the consolidated-report verifier, the cost-model regeneration, the NEXT-1 package builder and verifier, and the reviewer's checkout-independent verification procedure.

---

## 10. Reproducing the evidence

### 10.1 The reviewer's one-command procedure

```bash
cd "C:/Users/user/SIR program"
env -u PYTHONPATH -u PYTHONNOUSERSITE \
  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  scripts/sir_next1_reviewer_verification.py
```

This **performs** the verification rather than describing it: it recomputes both identities and the manifest's agreement, runs the package's own verifier in the main working tree, **materialises a fresh worktree of the submitted tag** and runs it there, reconciles the two result sets and **classifies every failure from evidence**, lists the historical artefacts a fresh checkout cannot contain, runs the checkout-independent checks **in the fresh checkout**, and reads the decision and requirement inventories **from the package itself**. It executes no experiment and modifies nothing in the repository.

### 10.2 The identity checks by hand

```bash
git -C "C:/Users/user/SIR program" rev-parse next1-prereg-submitted^{commit}
git -C "C:/Users/user/SIR program" show next1-prereg-submitted:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
git -C "C:/Users/user/SIR program" show next1-prereg-18d787ff:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
```

Must print `603bb09db186506cef8bafc4a3ee36824cccb1d4`, then `350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33`, then `18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad`.

### 10.3 The package's own checks

```bash
env -u PYTHONPATH -u PYTHONNOUSERSITE "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  scripts/sir_next1_verify_preregistration_package.py        # PASS: the NEXT-1 preregistration package verifies
env -u PYTHONPATH -u PYTHONNOUSERSITE "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  scripts/sir_next1_reviewer_handover_check.py               # PASS: every recomputed value matches the package's claims
env -u PYTHONPATH -u PYTHONNOUSERSITE "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  -m pytest -o addopts= -q tests/test_sir_next1_execution_identity.py \
                   tests/test_sir_next1_substrate_pinning.py \
                   tests/test_sir_next1_substrate_compatibility.py   # 56 passed
```

### 10.4 The scientific numbers

The consolidated figures in §4 and §5 derive from a single shared numerical source, `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`, generated by `scripts/sir_ice_derive_consolidated_metrics.py` (analysis-only: it reads records and writes one derived file) and checked by `scripts/sir_ice_verify_consolidated_reports.py` (PASS). **Two authoritative reports derive from that one source**, so the scientific interpretation and the programme-level gap assessment cannot drift apart.

---

## 11. The governing records

| The record | The purpose |
|---|---|
| `docs/SIR_DECISIONS_REGISTER.md` | the running decision record; **D9** carries the SiR-ICE closure |
| `docs/SIR_PROGRAMME_STATUS_2026-12-11.md` | **the programme's current status — the authoritative one-page position** |
| `docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md` | **the authoritative interpretation of the completed experiment** |
| `docs/SIR_BRANCH5_LEVEL2_EVIDENCE_GAP_ASSESSMENT_2026-12-10.md` | the authoritative programme-gap assessment and the experiment sequence |
| `docs/SIR_COMPREHENSIVE_RESEARCH_DOSSIER.md` | the consolidated research dossier: vision, architecture, development history, M1, the six capability categories |
| `docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md` | the workstream separation and the non-interference rules |
| `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` | **the authoritative NEXT-1 protocol** |
| `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md` | D9's source, measurement basis, candidate anchors and scoping |
| `docs/SIR_NEXT1_INDEPENDENT_REVIEW_HANDOVER.md` | **the reviewer's entry point: the exact digest, the verification instructions, the outstanding decisions and the questions requiring judgement** |
| `docs/SIR_NEXT1_INDEPENDENT_REVIEW_REQUEST.md` | the detailed review request |
| `docs/SIR_NEXT1_INDEPENDENT_VERIFICATION_RECORD.md` | the builder's verification of the submitted tag, with the probe evidence |
| `docs/SIR_STANDING_DIRECTIVES.md` | the standing directives that govern work in this repository |
| `docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md` | the engineering evidence, kept deliberately separate from the science |
| `docs/SIR_FUNDRAISING_EVIDENCE_BASE_2026-12-10.md` | the commercial evidence base, kept separate from both |
| `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json` | the single numerical source both reports derive from |
| `authorization/ungranted/sir_next1_preregistration_manifest.json` | the NEXT-1 package manifest — **under `ungranted/`, because it carries no execution authority** |

---

## 12. Ground rules for anyone working in this repository

1. **No experiment runs without a grant.** A grant names the package digest, the protocol digest and the unit count. **A preregistration, a review verdict, a passing verifier and a completed implementation are each necessary and none of them is a grant.**
2. **The substrate is pinned.** The substrate tree is a moving external object. Every bound file is identified by commit and per-file blob digest, and **the pin is enforced at the call site, not merely available in the library**.
3. **Defects are quarantined, not erased.** The 24 defective units remain on disk and excluded from the evidence; the ledger records the supersession.
4. **Claims carry their qualifications.** A positive estimate is reported with its confidence interval, its multiplicity correction and its failure to meet the frozen criterion, or it is not reported. **The engineering acceleration figures are reported as engineering and never enter a capability judgement.**
5. **Corrections preserve the superseded figure.** When a number is corrected, the superseded number is recorded with its reason — as the 4.01× → 2.61× and 6.67× → 4.84× corrections show.
6. **The authoritative documents win.** Where this README and a governing record disagree, **the governing record is correct and this README is the thing that is wrong** — see §13.

---

## 13. Provenance of this README

- **Written** 2026-12-12, at the owner's request, as a navigational and explanatory summary of the repository's work.
- **Authored by** the programme's assistant agent, from the governing records listed in §11 — **not from memory, and not from the session's own conclusions**. Every quantitative claim above carries its source document; where the sources disagree, the governing record is quoted and the discrepancy is preserved rather than smoothed (for example: the interaction's earlier raw-P2 basis gave +0.2917 against the preregistered L1 basis's +0.2899, with the same Holm-adjusted 0.078125; the L1 basis is the preregistered one and is the one used here).
- **This README is not a scientific record and does not supersede anything.** It is a navigational aid. **Where it disagrees with a governing record, the governing record wins.**
- **It makes no execution-readiness claim, and it asserts no authorisation.** The NEXT-1 package is under external review; D2–D9 are open; I1–I9 are outstanding; no NEXT-1 unit has been run.
- **Corrections to this README should be made as a new revision with the change noted**, and the underlying governing record updated first where the README is the thing that is in error.
