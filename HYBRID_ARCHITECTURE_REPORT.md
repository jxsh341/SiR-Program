# Project Icarus + Artificial Learning System (ALS) Hybrid Architecture Report

**Project Directory:** `C:\Users\user\SIR program\`
**Working Memory:** `C:\Users\user\SIR program\prototypes\`
**Report Status:** Stages 1-12B, including WCST and 2-back official cognitive benchmarks (2-back solved with discrete memory buffer)
**Audit:** 2026-11-04 full-codebase audit — see `AUDIT_REPORT.md`. Code defects fixed; measurement-methodology issues flagged inline below and in §14.

> **Measurement note (applies to every "Best Acc" in this report).** Unless stated otherwise, accuracies are the **best epoch on the evaluation split**, not a held-out test score. `final_acc` (the converged value) is recorded in every result JSON but was not used for the Cognitive Index. Several final values sit at or below chance — see §14. Treat the scores below as optimistic upper bounds.

---

## 1. Initial Goal

Prove that merging **Project Icarus** (anatomically constrained spiking neural networks with local plasticity) with **Artificial Learning System** (GNN + continuous SSM + BPTT) is feasible and beneficial through a working hybrid architecture that can handle temporal tasks where pure BPTT struggles.

The hypothesis: combining anatomically constrained spiking dynamics (SiLIF neurons, local plasticity rules) with deep learning components (GNN message passing, backpropagation through time) would produce a hybrid that outperforms either approach alone on temporal reasoning tasks — particularly reversal learning, working memory across long delays, and multi-cue binding (XOR).

---

## 2. Challenges: Before and Now

### Challenges Encountered Before (Resolved)

| Challenge | Evidence | Resolution |
|-----------|----------|------------|
| **Catastrophic forgetting in reversal learning** | Shared-weight architectures (COS-GNN Bridge, Global-Local HP, Manifold Spiking GNN) all failed at chance (~0.33–0.67) on reversal where mapping flips between phases | **Context-gated weight separation**: two independent sub-networks per mapping + context gate. Weight separation per context eliminates forgetting entirely. |
| **Real brain data access** | OpenNeuro API, S3, datalad, EEGDash, nilearn, Figshare — all 7 methods failed to stream/download ds003505/ds007739 connectome data | Found `ds007739-main` locally in SIR program directory. Processed DWI (sub-02) into structural connectome: 78 regions, 3792 streamlines, 360 connections (12% density), DTI FA mean 0.307. |
| **Local plasticity ineffectiveness** | Local plasticity norm ~0.0054 (non-zero but negligible vs BPTT updates); zero effect across 9+ architectures, all neuron models, all capacities | Confirmed local plasticity does not help any task. BPTT-driven weight separation is the effective mechanism. |
| **Manifold numerical instability** | Lorentz manifold + DvM differentiation produced NaN gradients from cosh/sinh/arccosh overflow even with clipping | Abandoned manifold approaches; switched to Euclidean LMU (Legendre Memory Unit) with mathematically stable orthogonalized memory. |
| **GNNLayer import / adjacency / tuple errors** | Multiple `ImportError`, `TypeError`, `RuntimeError` during context-gated hybrid development | Fixed import paths, removed unexpected kwargs, extracted SiLIF membrane potential from state tuple, carried state through all timesteps. |
| **2-Back discrete working memory** | LMU-only model failed at chance (d'=0, always predicting "match") | **Added discrete slot-based working memory buffer** alongside LMU. Buffer stores discrete stimulus identities with position-based lookup; LMU provides continuous temporal context. Combined model achieves d'=3.78, accuracy=0.87. |

### Challenges Remaining Now

| Challenge | Evidence | Status |
|-----------|----------|--------|
| **XOR at longer delays (delay=20, 50)** | Baseline: delay=20 → 0.625/0.375; delay=50 → 0.625/0.375. With stable LMU (LayerNorm) + order=16: delay=20 → 0.6667/0.6667; delay=50 → 0.6667/0.6667 | Improved above chance at both delays with stable LMU; loss still numerically high at delay=50 |
| **LMU order scaling** | Higher lmu_order needed for longer delays but causes numerical overflow at order=64 | Stable LMU (LayerNorm) + smaller LR (5e-4) allows order=32 at delay=50 without NaN |
| **Transfer gain on small tests** | Cross-task transfer gain ≈ 0 on small synthetic datasets | Needs larger datasets to demonstrate transfer advantage |

---

## 3. What We Did to Address the Challenges

### Approach 1: Context-Gated Hybrid (Reversal Learning)

Two independent SiLIF + GNN sub-networks per mapping + context gate. Weight separation per context eliminates forgetting.

**Result:** 1.0/1.0/1.0 on synthetic ring/small-world/modular topologies AND on real human connectome (ds007739 sub-02, 78 regions).

### Approach 2: GNN + LMU (Long Delay Working Memory)

Single GNN encoder → LMU cell → readout. LMU uses orthogonalized Legendre polynomial basis for mathematically stable memory.

**Result:** 0.8125 on delay=50 (vs chance 0.50).

### Approach 3: Hierarchical XOR (Node Cue Detection + LMU Integration)

Spatial stream: GNN → per-node cue scoring → max-pool. Temporal stream: LMU integrates cue vectors. Readout: XOR from LMU memory.

**Result:** 0.7167 avg / 0.85 best at delay=5; 0.8125 at delay=10; 0.8750 in cognitive benchmark.

### Approach 4: Discrete Working Memory Buffer (2-Back Fix)

Added a slot-based discrete working memory buffer alongside the LMU:
- Buffer stores stimulus identities as embedded vectors at indexed positions
- At timestep t, buffer writes stimulus[t] and reads stimulus[t-2] by position
- Cosine similarity between current and retrieved stimulus fed to comparator
- LMU provides continuous temporal context (kept for continuity)

**Result:** 2-back solved — accuracy 0.87 vs chance 0.50, d'=3.78 vs 0.00 with LMU-only.

### Approach 5: Integration Programme (Stages 1-6)

| Stage | Objective | Status |
|-------|-----------|--------|
| 1 | Unified Interface | ✅ Done (results near chance — see `AUDIT_REPORT.md` §4) |
| 2 | Shared State | ✅ Done (results near chance) |
| 3 | Joint Learning | ✅ Done (reversal 0.475 below chance) |
| 4 | Ablation | ⚠️ **Inconclusive** — every with/without variant produced identical results; the LP toggle was a no-op (see `AUDIT_REPORT.md` §4.3) |
| 5 | Cross-Task Transfer | ✅ Done (gain 0.0 on both transfers) |
| 6 | Continual Learning | ⚠️ **Inconclusive** — context gating produced bit-identical results to shared weights (see `AUDIT_REPORT.md` §4.4) |

Stages 1-6 are scaffolding and exploratory work; the load-bearing results are the standalone benchmark scripts (context-gated reversal, hierarchical XOR, GNN+LMU, WCST, 2-back, real-connectome validation).

---

## 4. Results Summary

### Final Scorecard (Synthetic Graphs)

| Task | Best Architecture | Best Result | Chance | Status |
|------|------------------|-------------|--------|--------|
| Reversal Learning | Context-gated hybrid | **1.0/1.0/1.0** | 0.33 | ✅ Solved |
| Long Delay (50 steps) | GNN + LMU | **0.8125** | 0.50 | ✅ Solved |
| Multi-cue XOR (delay=5) | Hierarchical (node detect + LMU) | **0.7167 avg / 0.85 best** | 0.50 | ✅ Solved |
| Multi-cue XOR (delay=10) | Hierarchical (lmu_order=16) | **0.8125** | 0.50 | ✅ Solved |
| Multi-cue XOR (delay=20) | Hierarchical + Stable LMU (order=16) | **0.6667** | 0.50 | ✅ Above chance |
| Multi-cue XOR (delay=50) | Hierarchical + Stable LMU (order=32, lr=5e-4) | **0.6667** | 0.50 | ✅ Above chance |
| 2-Back Working Memory | GNN + Discrete Buffer + LMU | **0.87** | 0.50 | ✅ Solved |

---

## 5. Stage 7-C: Cognitive Benchmarking (Hierarchical XOR)

| Capacity | Best Acc | Final Acc | Chance | Score (0-1) |
|----------|----------|-----------|--------|-------------|
| Memory | 0.8125 | **0.1875** | 0.50 | 0.6250 |
| Perception | 1.0000 | 1.0000 | 0.50 | 1.0000 |
| Reasoning | 0.8750 | **0.5000** | 0.50 | 0.7500 |
| Adaptation | 0.6154 | — | 0.50 | 0.2308 |
| **COGNITIVE INDEX** | | | | **0.6514** |

**How the Cognitive Index is computed:** each capacity is normalised as `(best_acc − 0.5) / 0.5`, clipped to [0, 1]; adaptation uses the mean of `phase_A_best` and `phase_B_best`. **`final_acc` is not used.** The index is therefore a best-epoch upper bound, not a generalisation estimate — and for memory and reasoning the converged model is at or below chance. See `AUDIT_REPORT.md` §4.1–4.2.

---

## 6. Stage 8: Unified Neural Architecture (SiLIF + GNN + LMU + BPTT)

| Capacity | Best Acc | Final Acc | Chance | Score (0-1) |
|----------|----------|-----------|--------|-------------|
| Memory | 0.8125 | 0.8125 | 0.50 | 0.6250 |
| Perception | 1.0000 | 1.0000 | 0.50 | 1.0000 |
| Reasoning | 0.5000 | 0.5000 | 0.50 | 0.0000 |
| Adaptation | 0.6154 | — | 0.50 | 0.2308 |
| **COGNITIVE INDEX** | | | | **0.4639** |

**Conclusion:** Modular integration (Option A) outperforms unified architecture (Option B) on reasoning and adaptation.

> **Superseded by §16 and §17.** This conclusion is computed from best-epoch scores on the evaluation split. Under a paired held-out protocol the gap collapses from +0.1875 to +0.0462 ± 0.1373 (CI spans zero, 3 ties / 1 loss / 1 win across 5 seeds). **§17 then showed the deeper problem:** on 19 of 30 cells *both* architectures equal the majority-class baseline of their test split, so they are the same trivial predictor — the comparison never had the discriminating power to separate them, and the legacy gap came entirely from the reasoning column (one lucky seed's best-epoch score 0.8750 in the modular run against one unlucky seed's 0.5000 in the unified run). The architectures are **not** shown to be equivalent; the benchmark is shown to be incapable of distinguishing them. See `AUDIT_REPORT.md` §4.1 and §16.3, §17.2.

---

## 7. Stage 8-B: XOR at Longer Delays

| Delay | Config | Best Acc | Final Acc |
|-------|--------|----------|-----------|
| 5 | order=8, baseline | 0.7500 | 0.7500 |
| 10 | order=16, baseline | 0.8125 | 0.8125 |
| 20 | order=16, stable LMU | **0.6667** | **0.6667** |
| 50 | order=32, stable LMU, lr=5e-4 | **0.6667** | **0.6667** |

---

## 8. Stage 9: Real Connectome Validation — All 4 Capacities

**Data:** ds007739-main sub-02, 78 regions, 360 connections (12% of the 3003 possible undirected pairs)

| Capacity | Best Acc | Final Acc | Chance | Status |
|----------|----------|-----------|--------|--------|
| Memory | 0.6667 | 0.6667 | 0.50 | ✅ Above chance |
| Perception | 0.5417 | **0.4167** | 0.50 | ⚠️ Best barely above chance; converged value below chance |
| Reasoning (delay=5) | 0.6667 | 0.6667 | 0.50 | ✅ Above chance |
| Reasoning (delay=10) | 1.0000 | 1.0000 | 0.50 | ✅ Perfect |
| Adaptation | 0.8000 | — | 0.50 | ⚠️ `phase_A_best`; see below |

**Adaptation detail (real connectome):** `phase_A_best` 0.8000, `phase_A_test` 0.6667, `phase_B_best` 0.8000, `phase_B_test` 0.6667, **`phase_A_retention_after_B` 0.3333** — i.e. the converged adaptation result is *below chance* retention, indicating forgetting rather than preserved performance. The "0.8000" headline is the best epoch of phase A, not the retained capability.

**Previously documented:** Context-gated hybrid achieves **1.0/1.0/1.0** (Phase A / Phase B / Retention) on real human structural connectome for reversal learning.

**Generalization caveat:** the same context-gated model family falls **below chance** on other task types — multi-cue XOR 0.3750 and long-delay-50 0.3125 (`prototypes/results/context_gated_hybrid_generalization.json`). The 1.0/1.0/1.0 reversal result therefore does not establish generalisation across tasks. See `AUDIT_REPORT.md` §4.5.

---

## 9. Stage 10: Wisconsin Card Sorting Test (WCST)

**Official cognitive benchmark for cognitive flexibility / reversal learning.**

120 trials, 3 rule switches (color → shape → number), 4 reference cards (chance = 0.25).

| Metric | Result |
|--------|--------|
| Best accuracy | **0.8333** |
| Test accuracy | **0.8333** |
| Rule switches completed | 3/3 |
| Categories completed | [1, 2, 0] (all 3 rules) |
| Perseverative score | 1.0000 |
| Chance | 0.25 |

**Result:** WCST solved — model learns to switch sorting rules without explicit warning, demonstrating cognitive flexibility. Well above chance (0.8333 vs 0.25).

---

## 10. Stage 11: 2-Back Working Memory Task

**Official cognitive benchmark for working memory with delay.**

### Stage 11-A: LMU-Only (Failed)
20 sequences × 100 trials each (2000 total), 8 stimuli, 50% target rate.

| Metric | Result |
|--------|--------|
| Test accuracy | 0.5051 (chance: 0.50) |
| Hit rate | 1.0000 |
| False alarm rate | 1.0000 |
| Miss rate | 0.0000 |
| Correct rejection rate | 0.0000 |
| **d' (sensitivity)** | **0.0000** |

**Result:** LMU-only failed — model predicts "match" on everything (d'=0). The LMU stores continuous integrated signal, not discrete item identities.

### Stage 11-B: LMU + Discrete Memory Buffer (Solved)

Added a slot-based discrete working memory buffer alongside the LMU. Buffer stores stimulus identities at indexed positions; at timestep t, buffer writes stimulus[t] and reads stimulus[t-2] by position lookup. Cosine similarity between current and retrieved stimulus is fed to the comparator.

10 sequences × 60 trials each (600 total), 6 stimuli, 50% target rate, buffer capacity = 60 (no overwriting).

| Metric | Result |
|--------|--------|
| Test accuracy | **0.8707** (chance: 0.50) |
| Hit rate | **1.0000** |
| False alarm rate | **0.2459** |
| Miss rate | **0.0000** |
| Correct rejection rate | **0.7541** |
| **d' (sensitivity)** | **3.7777** |

**Result:** 2-back solved — perfect hit rate (1.0000), zero misses, strong sensitivity (d'=3.78). The discrete buffer correctly stores and retrieves discrete stimulus identities, which the LMU alone cannot do.

### Stage 12: Dual-Memory 2-Back (LMU + Differentiable Slot Buffer)

Upgraded to fully differentiable slot buffer with content-based addressing (from CMM, arXiv:2610.07907). Slot keys are learnable parameters; reads use content-based addressing (softmax over similarity); writes use soft assignment. Bidirectional interface allows STM↔LTM content exchange.

10 sequences × 60 trials each (600 total), 6 stimuli, 50% target rate, buffer capacity = 60.

| Metric | Result |
|--------|--------|
| Test accuracy | **0.9569** (chance: 0.50) |
| Hit rate | **1.0000** |
| False alarm rate | **0.0820** |
| Miss rate | **0.0000** |
| Correct rejection rate | **0.9180** |
| **d' (sensitivity)** | **4.4822** |

**Result:** 2-back solved with differentiable buffer — perfect hit rate (1.0000), near-zero false alarms (0.0820), strong sensitivity (d'=4.48). The differentiable buffer with content-based addressing outperforms the deterministic version (d'=3.78 → 4.48, accuracy 0.87 → 0.96).

---

### Stage 12-B: Dual-Memory on Memory Task (Long-Delay Recall)

Tests whether dual-memory (LMU + discrete buffer) helps long-delay recall.
Compares with LMU-only result (0.8125 from Stage 7-C).

80 samples, delay=5 steps, buffer capacity=64.

| Metric | Result |
|--------|--------|
| Test accuracy | 0.4375 (chance: 0.50) |
| Best accuracy | 0.8125 |

**Result:** Dual-memory does NOT help long-delay recall — LMU-only (0.8125) outperforms dual-memory (0.4375). This confirms component specialization: LMU excels at continuous signal integration for long-delay memory, while the discrete buffer excels at discrete item working memory (2-Back). Combining them doesn't help pure memory tasks — they're specialized for different purposes.

---

## 11. Key Architectural Insights

| Insight | Evidence |
|---------|----------|
| Context-gated weight separation eliminates catastrophic forgetting **on the reversal task** | Reversal: 1.0/1.0/1.0 synthetic + real connectome; WCST: 0.8333 with 3 rule switches. **Scope limit:** the same model family generalises *below chance* to XOR (0.3750) and long-delay-50 (0.3125) |
| LMU provides mathematically stable long-delay continuous memory | Long delay: 0.8125 vs chance 0.50 |
| Hierarchical separation (spatial detection + temporal integration) solves graph-based XOR | XOR: 0.72 avg / 0.85 best over 6 seeds vs ~0.44 previous; `final_acc == best_acc` for every seed |
| Stable LMU (LayerNorm) enables longer delays | XOR delay=20: 0.6667; delay=50: 0.6667 |
| Local plasticity: **not measured where it was logged** | The 0.0054 norm comes from scripts that computed the update but never applied it to the weights; the headline results ran with LP disabled. The `option*` family does apply a genuine three-factor rule. See `AUDIT_REPORT.md` §4.6 |
| Manifold approaches are numerically unstable | NaN from cosh/sinh/arccosh overflow; abandoned |
| Spatial intelligence ≠ temporal intelligence | GNN handles space, LMU handles time — separation is beneficial |
| Weight separation > shared weights for conflicting mappings | Context gating solves reversal (single seed per topology). **Stage 6 did not replicate this** — context-gated and shared-weight conditions were bit-identical |
| Modular integration > unified architecture | Cognitive Index: 0.6514 (modular) vs 0.4639 (unified). Both are best-epoch statistics on the evaluation split, computed identically — internally consistent, but neither is held-out |
| Different memory types need different mechanisms | LMU: continuous signal (long-delay: 0.8125); Discrete buffer: discrete items (2-back: d'=3.78→4.48). Hybrid handles both but doesn't help pure memory tasks (0.8125→0.4375). |
| Real connectome supports 4 of 5 capacities | Memory 0.6667, Perception 0.5417 (final 0.4167), Reasoning 1.0000 (d=10), Adaptation 0.8000 best / 0.3333 retention |

---

## 12. Key Files

| File | Purpose |
|------|---------|
| `HYBRID_ARCHITECTURE_REPORT.md` | This report |
| `STAGE8_UNIFIED_ARCHITECTURE_REPORT.md` | Stage 8 separate report |
| `prototypes/context_gated_hybrid.py` | Context-gated SiLIF + GNN (reversal) |
| `prototypes/context_gated_lmu.py` | Context-gated LMU hybrid |
| `prototypes/context_gated_hybrid_real_connectome.py` | Test on real human connectome |
| `prototypes/gnn_lmu_single.py` | GNN + LMU (long delay) |
| `prototypes/xor_hierarchical.py` | Hierarchical XOR model |
| `prototypes/xor_hierarchical_verify.py` | Multi-seed XOR verification |
| `prototypes/stage1_unified_interface.py` | Stage 1: unified training interface |
| `prototypes/stage2_shared_state.py` | Stage 2: shared working memory |
| `prototypes/stage3_joint_learning.py` | Stage 3: multi-task joint model |
| `prototypes/stage4_ablation.py` | Stage 4: component ablation |
| `prototypes/stage5_cross_task_transfer.py` | Stage 5: transfer learning |
| `prototypes/stage6_continual_learning.py` | Stage 6: continual learning |
| `prototypes/stage7c_cognitive_benchmark_hierarchical.py` | Stage 7-C: cognitive benchmark with hierarchical XOR |
| `prototypes/stage8_unified_architecture.py` | Stage 8: unified neural architecture |
| `prototypes/stage8b_minimal.py` | Stage 8-B: XOR delay=20 focused test |
| `prototypes/stage8b_minimal_delay50.py` | Stage 8-B: XOR delay=50 focused test |
| `prototypes/stage8b_minimal_delay50_order32.py` | Stage 8-B: XOR delay=50 order=32 test |
| `prototypes/stage9_real_connectome_all4.py` | Stage 9: real connectome all 4 capacities |
| `prototypes/stage10_wcst.py` | Stage 10: WCST cognitive benchmark |
| `prototypes/stage11_twoback.py` | Stage 11-A: 2-back LMU-only (failed) |
| `prototypes/stage11b_twoback_discrete.py` | Stage 11-B: 2-back with discrete buffer (full version) |
| `prototypes/stage11b_fast.py` | Stage 11-B: 2-back discrete buffer (fast test) |
| `prototypes/stage11b_fixed.py` | Stage 11-B: 2-back discrete buffer (fixed, working) |
| `prototypes/stage12_dual_memory.py` | Stage 12: dual-memory 2-back (LMU + differentiable slot buffer) |
| `prototypes/stage12b_dual_memory_memory_task.py` | Stage 12-B: dual-memory on memory task (LMU + discrete buffer) |
| `prototypes/diagnose_ablation_identical.py` | Root-cause diagnostic for the Stage 4 / ablation no-op |
| `prototypes/results/*.json` | All experiment results |
| `src/core.py` | GraphData, base classes, surrogate gradients |
| `src/strategies/__init__.py` | Strategy package exports |
| `src/strategies/silif_integration.py` | SiLIF + GNN + readout + local plasticity |
| `src/verification.py` | 10-check standalone framework verification (no pytest needed) |
| `tests/test_framework.py` | 30 pytest contract tests for the `src/` framework |
| `pytest.ini`, `requirements.txt` | Test config and dependency pinning |
| `AUDIT_REPORT.md` | 2026-11-04 full-codebase audit — findings, fixes, open items |
| `ds007739-main/sub-02/dwi/connectome.npy` | Real structural connectome (78 regions) — **the only dataset file the experiments load** |
| `ds007739-main/sub-02/dwi/region_map.npy` | Parcellation ↔ region mapping |
| `ds007739-main/sub-02/dwi/sub-02_run-01_FA.nii.gz` | DTI FA map from the DWI fit |

---

## 13. Bottom Line

The Icarus + ALS hybrid is **feasible**. After the Stage 13 held-out validation (§15), the picture is sharper than the legacy best-epoch scores suggested.

**Demonstrated under held-out evaluation (5 seeds, 95% CI):**
1. **Perception (hub detection)** — 0.9700 ± 0.0322 synthetic, 0.6250 ± 0.0611 real connectome. *The one capacity that survives cleanly, and it improves on the real connectome.*
2. **Context-gated reversal learning** — phase A 1.0000 ± 0.0000, phase B 1.0000 ± 0.0000, retention 1.0000 ± 0.0000 on synthetic ring (5/5 seeds perfect); 0.9437 ± 0.1562 / 0.9375 ± 0.1735 / 0.9437 ± 0.1562 on the real connectome (4/5 seeds perfect). *The program's strongest claim, now on a sound footing.*
3. **Working memory (identity-recall, Stage 14)** — 1.0000 ± 0.0000 on 5/5 seeds, against majority baselines of 0.5400 ± 0.0471. *The old "memory" result was 0.5350 because the task asked about cue POSITION, which a mean-pooled encoder provably cannot represent. The corrected task asks about cue IDENTITY and the existing architecture solves it perfectly — the fix was to the benchmark, not the model (§18.5).*
4. **Context-dependent adaptation (contextual-recall, Stage 14)** — 1.0000 ± 0.0000 on 5/5 seeds, against a 0.5250 ± 0.0310 baseline. *The old "adaptation" task was ill-posed: phase A and phase B had bit-identical inputs with exactly opposite labels. The corrected task gives the phases a real context channel, and the phases are separable by construction (§18.2, §18.5).*
5. **2-Back discrete working memory** — 0.9569, d'=4.4822 (LMU + differentiable discrete buffer). *Reproduced on re-run; not re-run under the 13 protocol.*
6. **Multi-cue XOR** — solved *perfectly* on some seeds (1.0000) and *not at all* on others (≈0.525). An optimisation bistability, not a general capability. The gate confirms the task is identifiable (probe 1.0000), so the failures are real optimisation failures.

**Not demonstrated under held-out evaluation:**
- **Position memory (the legacy memory task)** — not "failed to learn": **provably unsolvable** in a permutation-invariant encoder. Rotating the cue by N/2 changes the representation by 1.19e-07 while flipping the label on 100% of samples (§17.3). With a `positional` readout the task becomes *representable* and is solved outright on 2 of 5 seeds (1.0000, 1.0000) while the other 3 never escape initialisation — the same optimisation bistability as XOR (§18.5).
- **The legacy adaptation task** — **ill-posed**: phase A and phase B had bit-identical inputs with exactly opposite labels, so no deterministic model could fit it (§18.2). The capability itself is demonstrated by the context-gated architecture (1.0/1.0/1.0, 15/15 synthetic runs) and by `contextual-recall` (1.0000 ± 0.0000).

**Architecture comparison (Stage 15, §19) — resolved, with a different answer than the program originally claimed:**
- On the tasks **both** architectures can represent, they are **exactly equivalent**: paired per-seed difference **+0.0000 ± 0.0000**, 5 exact ties out of 5, on *both* identity-recall and contextual-recall.
- The difference is **the representational envelope, not the score**: the unified architecture (GNN → `h.mean(dim=1)` → SiLIF → LMU) is **structurally dead** on position-recall — no node-identity mechanism, so no training could make it answer "which half of the ring". The modular architecture can attempt it and solves it on 2 of 5 seeds.
- **The original claim ("modular scores higher", legacy gap +0.1875) was an artefact** of one lucky best-epoch on the reasoning column, and Stage 13-D already showed it does not survive held-out evaluation.
- **The defensible claim is:** modular integration extends the set of tasks the system can *express at all*. If the SIR integration needs spatial/topological memory — which a human connectome strongly suggests — a purely unified readout cannot deliver it, not because it trains badly but because it cannot represent the answer.

**Methodological finding that supersedes the above:** "chance = 0.50" was the wrong baseline for every capacity. The test splits are small (40 samples) and imbalanced — memory's majority-class rate is **0.5750**, which is exactly the reported seed-42 memory accuracy. Every capacity must now be scored against its own majority-class baseline, and the held-out CI must exclude it (§17). **Stage 14 adds the missing gate:** every task is now checked for *identifiability* before training — structurally (does the label depend on node identity?) and empirically (does the architecture's own representation expose it?) — so a broken benchmark can no longer produce a plausible-looking number (§18.1).

**Architectural philosophy (revised by the held-out data):** The modular-over-unified preference was the program's headline architectural claim, and it does not survive a proper generalisation measurement — not because unified wins, but because **both** architectures are at chance on memory and adaptation and both solve perception, so the comparison never had the discriminating power to separate them. What the held-out evidence *does* support: (a) spatial intelligence doesn't have to be temporal intelligence — the context-gated reversal architecture solves reversal perfectly on 15/15 synthetic runs while the same architecture falls *below* chance on XOR and long-delay (§15.5); (b) different types of memory need different mechanisms — the discrete buffer solves 2-back (d'=4.48) while the LMU-only model does not (d'=0.00), and combining them hurts continuous-signal recall (0.8125→0.4375); (c) an architecture specialised for switching between contradictory mappings can achieve zero forgetting, which is the one capability demonstrated robustly across seeds and topologies. The general principle that components must be matched to task demands stands; the claim that modular *beats* unified does not.

**Methodological note:** every score in this report is a best-epoch statistic on the evaluation split unless explicitly marked as held-out. `AUDIT_REPORT.md` §4 and §15 document the difference, and `prototypes/verify_stage13_protocol.py` proves the held-out protocol does not leak.

SIR now has experimentally demonstrated architectural foundations for the capacities that survive held-out evaluation, validated on both synthetic graphs and real human brain imaging data (ds007739 sub-02 connectome) — with the measurement caveats above.

---

## 14. Audit Findings (2026-11-04)

Full detail in `AUDIT_REPORT.md`. Code defects were fixed and re-verified; measurement issues are documented rather than silently rewritten.

### 14.1 Code defects fixed
| Defect | Impact |
|--------|--------|
| `SiLIFIntegration.forward()` passed the `(u, w, s)` state tuple to `nn.Linear` | `TypeError` on **every** call — the only concrete `IntegrationStrategy` in `src/` could not run |
| `IntegrationOutput.spiking_state` returned a tuple | Broke the spike-ratio metric in `final_experiment.py` / `extended_experiment.py` |
| `init_state()` returned a tensor, `forward()` returned a tuple | `AttributeError: 'tuple' object has no attribute 'detach'` in truncated-BPTT loops |
| `GNNLayer` hard-coded `in_dim * 2` message width | `RuntimeError` whenever `GraphData.edge_features` were supplied |
| `src/strategies/__init__.py` missing | Package imported only via implicit namespace packages |
| Unreachable single-output return branch in `forward()` | Dead code; contract now explicit |

### 14.2 Structural gaps closed
Version control initialised (196 files tracked, raw 1.2 GB imaging excluded, processed connectome artifacts tracked). Test suite added: **30 pytest contract tests + 10 standalone verification checks, all passing.** Dependency pinning (`requirements.txt`), `pytest.ini`, and `.gitattributes` added.

### 14.3 Methodological issues (open — need a decision)
The Cognitive Index uses best-epoch accuracy on the evaluation split. Re-running Stages 7-C and 9 with a proper train/validation/test split would make the modular-vs-unified comparison a genuine generalisation result — and would be the single highest-value next experiment.

**→ Resolved by Stage 13 (see §15).**

---

## 15. Stage 13: Held-Out Validation of Stages 7-C and 9

### 15.1 Protocol

Stage 13 re-runs the Stage 7-C and Stage 9 benchmarks with the evaluation leak closed:

1. **One** stratified 60/20/20 train/validation/test split per capacity.
2. Train on the train split only.
3. After every epoch, evaluate on the **validation** split; keep the checkpoint with the best validation accuracy.
4. After training, load that checkpoint and evaluate on the **test** split **exactly once**.
5. Repeat over **5 seeds**, each with fresh data *and* fresh model initialisation; report mean ± 95% CI (t-distribution).

Model definitions, data generators and hyperparameters are imported **verbatim** from `stage7c_cognitive_benchmark_hierarchical.py` and `stage9_real_connectome_all4.py` — the only thing that changes is the evaluation protocol. The final-epoch test accuracy is also recorded, for direct comparison with the legacy `final_acc`.

**The leak is provably closed.** `prototypes/verify_stage13_protocol.py` instruments `eval_split` and asserts that the test split is never evaluated during training and is touched exactly twice afterwards (once with the selected checkpoint, once with the final one), that the selected checkpoint is the validation argmax, and that the splits are disjoint, complete and stratified. **6/6 checks pass.**

Configuration: 200 samples per capacity, 25 epochs, 5 seeds.

### 15.2 Synthetic graphs (Stage 7-C re-run, 30 nodes)

| Capacity | Legacy best-epoch | Legacy final | **Held-out test (95% CI)** | Per-seed range | Verdict |
|---|---|---|---|---|---|
| Memory | 0.8125 | 0.1875 | **0.5350 ± 0.0416** | [0.500, 0.575] | ⚠️ CI touches chance |
| Perception | 1.0000 | 1.0000 | **0.9700 ± 0.0322** | [0.938, 1.000] | ✅ holds up |
| Reasoning (delay 5) | 0.8750 | 0.5000 | **0.7200 ± 0.3176** | [0.525, 1.000] | ⚠️ bimodal |
| Adaptation phase A | 0.6154 | 0.6250 | **0.5250 ± 0.0219** | [0.500, 0.550] | ⚠️ marginal |
| Adaptation phase B | 0.6154 | 0.6250 | **0.5250 ± 0.0219** | [0.500, 0.550] | ⚠️ marginal |
| Adaptation retention | 0.6154 | 0.3750 | **0.4750 ± 0.0219** | [0.450, 0.500] | ❌ at/below chance |

### 15.3 Real human connectome (Stage 9 re-run, 78 regions)

| Capacity | Legacy best-epoch | Legacy final | **Held-out test (95% CI)** | Per-seed range | Verdict |
|---|---|---|---|---|---|
| Memory | 0.6667 | 0.6667 | **0.5200 ± 0.0405** | [0.475, 0.550] | ⚠️ CI touches chance |
| Perception | 0.5417 | 0.4167 | **0.6250 ± 0.0611** | [0.588, 0.700] | ✅ holds up (improved) |
| Reasoning (delay 5) | 0.6667 | 0.6667 | **0.6200 ± 0.2647** | [0.500, 1.000] | ⚠️ bimodal |
| Adaptation phase A | 0.8000 | 0.6667 | **0.5100 ± 0.0278** | [0.500, 0.550] | ⚠️ CI touches chance |
| Adaptation phase B | 0.8000 | 0.6667 | **0.5100 ± 0.0354** | [0.475, 0.550] | ⚠️ CI touches chance |
| Adaptation retention | 0.8000 | 0.3333 | **0.4600 ± 0.0809** | [0.350, 0.500] | ❌ at/below chance |

### 15.4 What the held-out numbers say

**Perception is the one capacity that survives cleanly.** Synthetic 0.9700 ± 0.0322 against a legacy 1.0000 — and on the real connectome it *improves*, 0.5417 → 0.6250 ± 0.0611. This is the most trustworthy result in the program.

**Memory does not survive.** The legacy 0.8125 was a best-epoch artefact: the converged model was already at 0.1875, and the held-out estimate is 0.5350 ± 0.0416 (synthetic) and 0.5200 ± 0.0405 (real) — both with CIs that include chance. The long-delay recall result should be treated as **not demonstrated**.

**Reasoning is bimodal, not merely weak.** The mean (0.7200 synthetic, 0.6200 real) is meaningless on its own. The per-seed detail shows the real behaviour:

| Seed | Synthetic reasoning (d5) | Selected epoch | Real reasoning (d5) | Selected epoch |
|---|---|---|---|---|
| 42 | 0.5500 | 0 | 0.5500 | 0 |
| 43 | **1.0000** | 3 | 0.5000 | 0 |
| 44 | 0.5250 | 0 | 0.5250 | 0 |
| 45 | 0.5250 | 0 | 0.5250 | 0 |
| 46 | **1.0000** | 3 | **1.0000** | 1 |

This is an **optimisation bistability**, not a data problem: the seeds that solve XOR reach a perfect solution within 1–3 epochs (validation keeps improving, so selection picks epoch 1–3); the seeds that fail never improve on validation at all (selection picks epoch 0, the untrained model). A single-seed best-epoch score of 0.875 therefore said nothing about how often the task is actually solved. The honest statement is: **XOR is solved perfectly on some seeds and not at all on others**, and the mechanism of failure is that training never escapes the initialisation.

**Adaptation does not survive in the Stage 7-C model.** The `ContextGatedAdaptation` model used for the Stage 7-C "adaptation" capacity is at chance held-out (0.5250 ± 0.0219 synthetic, 0.5100 ± 0.0278 real), and its retention is *below* chance in both settings (0.4750 and 0.4600). Note this is a **different architecture** from the standalone `context_gated_hybrid.py` model that produces the program's headline 1.0/1.0/1.0 reversal result — see §15.5.

**What this does and does not change.** The Cognitive Index comparison (0.6514 modular vs 0.4639 unified) is still a best-epoch comparison, because Stage 8 (the unified architecture) has not been re-run under this protocol. That re-run is the remaining item before the modular-over-unified claim can be called a generalisation result.

### 15.5 Stage 13-C: context-gated reversal under the held-out protocol

The program's single strongest claim — context-gated reversal scoring 1.0/1.0/1.0 on three synthetic topologies and on the real human connectome — came from **one seed per topology**, and the legacy protocol evaluated the phase-B test split after *every* epoch and reported the maximum (`phase_b_accs` in `context_gated_hybrid.py`). Stage 13-C re-runs it under the same protocol as 13-A/13-B: stratified 60/20/20 splits, validation-based checkpoint selection, one test evaluation per phase, 5 seeds.

| Topology | Phase A | Phase B | Retention |
|---|---|---|---|
| ring (30 nodes) | **1.0000 ± 0.0000** | **1.0000 ± 0.0000** | **1.0000 ± 0.0000** |
| small_world (30 nodes) | **1.0000 ± 0.0000** | **1.0000 ± 0.0000** | **1.0000 ± 0.0000** |
| modular (30 nodes) | **1.0000 ± 0.0000** | 0.9500 ± 0.1388 | **1.0000 ± 0.0000** |
| **real connectome (78 regions)** | 0.9437 ± 0.1562 | 0.9375 ± 0.1735 | 0.9437 ± 0.1562 |

Per seed, real connectome: 1.0/1.0/1.0 (seed 42), 1.0/1.0/1.0 (43), 1.0/0.6875/1.0 (44), 0.7188/1.0/0.7188 (45), 1.0/1.0/1.0 (46).

The headline reversal claim **survives**. On all three synthetic topologies, every one of the 5 seeds reaches a perfect 1.0 on phase A and a perfect 1.0 on retention — that is, the reversal is acquired and *kept*, with zero forgetting, in 15 of 15 synthetic runs. Phase B is perfect in 14 of 15 (the one exception is modular seed 43 at 0.7500). On the real human connectome, 4 of 5 seeds are perfect and the fifth is weaker (0.7188 on phase A and retention), which is why the CI is wide despite the high mean. This is the strongest evidence in the program, now on a sound footing with five independent seeds.

*Two protocol notes on this result:* (1) Stage 13-C keeps the legacy training loop **byte-identical** to `context_gated_hybrid.py` — including its fixed (unshuffled) training order — because 13-C is a re-test of the legacy claim under a better *evaluation* protocol, not a training change. An earlier draft shuffled the training order each epoch; that made results depend on the unseeded global NumPy RNG state and was reverted. (2) The legacy protocol evaluated the phase-B test split after *every* epoch and reported the maximum (`phase_b_accs`), which is the same selection leak found elsewhere — so the legacy 1.0/1.0/1.0 and the held-out 1.0/1.0/1.0 are not the same statistic, and the held-out one is the one to trust.

*(Full results: `prototypes/results/stage13c_context_gated_*.json`.)*

---

## 16. Stage 13-D: Modular vs Unified, Held-Out

Stage 13-A re-ran the **modular** architecture (Stage 7-C). Stage 13-D re-ran the **unified** architecture (Stage 8) under the identical protocol, and — crucially — the two stages use **byte-identical data generators** (verified by diffing `generate_memory_data`, `generate_perception_data`, `generate_reasoning_data` and `generate_adaptation_data` across the two modules). The comparison is therefore properly *paired*: same data, same seeds, same protocol, different architecture.

### 16.1 The Cognitive Index, both ways

| Architecture | Memory | Perception | Reasoning | Adaptation | Cognitive Index |
|---|---|---|---|---|---|
| **Legacy** — modular (Stage 7-C) | 0.6250 | 1.0000 | 0.7500 | 0.2308 | **0.6514** |
| **Legacy** — unified (Stage 8) | 0.6250 | 1.0000 | 0.0000 | 0.2308 | **0.4639** |
| | | | | | legacy gap **+0.1875** |
| **Held-out** — modular (Stage 13-A) | 0.0700 | 0.9400 | 0.4400 | 0.0500 | **0.3750 ± 0.1667** |
| **Held-out** — unified (Stage 13-D) | 0.0900 | 0.9450 | 0.2300 | 0.0500 | **0.3288 ± 0.1277** |
| | | | | | held-out gap **+0.0462** |

**Paired per-seed difference: +0.0462 ± 0.1373 — the 95% CI spans zero.** Across the 5 paired seeds: 3 exact ties, 1 loss for modular (seed 45, −0.0125), 1 win (seed 46, +0.2437).

### 16.2 Per-capacity held-out means

| Capacity | Modular | Unified | Difference |
|---|---|---|---|
| Memory | 0.5350 | 0.5450 | −0.0100 |
| Perception | 0.9700 | 0.9725 | −0.0025 |
| Reasoning (delay 5) | 0.7200 | 0.6150 | +0.1050 |
| Adaptation phase A | 0.5250 | 0.5250 | +0.0000 |
| Adaptation phase B | 0.5250 | 0.5250 | +0.0000 |
| Adaptation retention | 0.4750 | 0.4750 | +0.0000 |

The two architectures produce **identical held-out accuracy on memory (5/5 seeds), adaptation (5/5), perception (4/5) and reasoning (4/5)** — they differ on exactly one capacity in one seed each.

### 16.3 What this means for the program's central conclusion

**The "modular beats unified" conclusion does not survive held-out evaluation.** The legacy +0.1875 gap was produced entirely by the *reasoning* column: the modular architecture's best-epoch reasoning accuracy was 0.8750 on one lucky seed and the unified architecture's was 0.5000 on one unlucky seed. Under a paired held-out protocol the gap shrinks to +0.0462 with a CI that includes zero, and modular does not even win most seeds.

This is not a case of unified beating modular either. Both architectures are **at chance on memory** (0.5350 vs 0.5450) and **at chance with below-chance retention on adaptation** (0.5250 / 0.4750). Both solve perception (0.9700 vs 0.9725). Reasoning is seed-dependent for both. The honest conclusion is:

> **On the evidence available, the modular and unified architectures are statistically indistinguishable.** The reviewer's Option A recommendation is not supported by a generalisation measurement — not because unified wins, but because neither architecture demonstrates the memory or adaptation capability that the comparison was supposed to discriminate.

The legacy comparison was not merely optimistic about the magnitude of the gap; it was optimistic about its *existence*. Both the +0.1875 gap and the 0.4639-vs-0.6514 index were computed from best-epoch scores on the evaluation split, and those scores came from single seeds.

### 16.4 Reproducibility note

Stage 13-D was run at `OMP_NUM_THREADS=1` after a multi-threaded run stalled to <8% CPU with the machine otherwise idle — the unified architecture executes tens of thousands of tiny (30-node, hidden_dim=64) tensor ops, so OpenMP barrier overhead dominates. Thread count does not change the results: seed 42 reproduced **exactly** (memory 0.5750, perception 0.9375, reasoning 0.5500, adaptation 0.5000/0.5000/0.5000) across 5-thread and 1-thread runs.

*(Results: `prototypes/results/stage13d_unified_heldout_part*.json`, `prototypes/results/stage13_modular_vs_unified_heldout.json`.)*

---

## 17. Stage 13-E: What the Held-Out Numbers Actually Measure

A follow-up probe asked a question the Stage 13 protocol did not: **is the held-out accuracy a learned capability, or is it the majority-class baseline of the split?**

The answer for several capacities is the latter — and it explains the otherwise strange pattern where two architecturally *different* models produced **identical** accuracies on 26 of 30 cells.

### 17.1 The majority-class baseline is not 0.5

The reports used "chance = 0.50" for every capacity. But the test splits are small (40 samples) and the label distributions are *not* balanced:

| Capacity | test class counts (seed 42) | majority-class baseline |
|---|---|---|
| Memory | [17, 23] | **0.5750** |
| Reasoning | [18, 22] | **0.5500** |
| Adaptation A / B | [20, 20] | 0.5000 |
| Perception | [40, 40] | 0.5000 |

A model that predicts one class for every sample scores the majority-class rate. For memory, that is **exactly 0.5750 — the reported held-out accuracy for seed 42**.

### 17.2 The two architectures agree because they are the same trivial predictor

`prototypes/diagnose_majority_class_baseline.py` compares every Stage 13-A and 13-D cell against its split's majority-class baseline:

| Capacity | majority-class mean | modular | unified | cells where **both** = baseline |
|---|---|---|---|---|
| Memory | 0.5350 | 0.5350 | 0.5350 | **5/5** |
| Perception | 0.5000 | 0.9700 | 0.9725 | 0/5 |
| Reasoning | 0.5250 | 0.7200 | 0.6150 | 3/5 |
| Adaptation phase A | 0.5250 | 0.5250 | 0.5250 | **5/5** |
| Adaptation phase B | 0.5250 | 0.5250 | 0.5250 | **5/5** |
| Retention | 0.5250 | 0.4750 | 0.4750 | 1/5 |

**19 of 30 cells equal the majority-class baseline for both architectures.** On memory and adaptation, both models score *identically to the baseline on 5/5 seeds* — they are not two models that happen to agree, they are the same constant predictor. Their agreement was never evidence of architectural equivalence.

Note also that **retention (0.4750) is *below* the majority-class baseline (0.5250)** on 4 of 5 seeds. The model is not merely failing to retain — it is systematically wrong, having learned the phase-B mapping and applied it to phase-A inputs.

### 17.3 The memory task is unsolvable in this architecture — and this is provable

`prototypes/probe_memory_task_identifiability.py` shows why, with no training involved:

- The memory label is **which half of the ring the cue node occupies** (node index < 15).
- The GNN encoder ends with `h.mean(dim=1)` — **mean pooling over nodes**.
- In a regular ring every node has exactly 2 in-neighbours and 2 out-neighbours, so the pooled sum is *provably independent of where the cue sits*.
- Measured: rotating the cue by N/2 changes the representation by **1.19e-07** (float noise), while flipping the label on **100%** of samples.

**The label is not a function of the representation the model sees.** No amount of training can recover it.

Linear probes confirm the mechanism from both sides:

| Probe | Result |
|---|---|
| label from the pooled representation | 0.5750 (= majority-class rate; no signal) |
| cue node *index* from the pooled representation | 0.0750 (chance 0.0333) |
| label from the **raw per-node** features | **0.9500** |
| perception label from the pooled representation | **0.9500** |

The information is present in the node features and is destroyed by the pooling before the readout ever sees it. Perception survives because its label ("hub vs uniform") *is* permutation-invariant, so a permutation-invariant pooled representation can represent it.

So the memory result is **not** "the model failed to learn". It is **"the task admits no solution in this architecture"** — the benchmark and the encoder are mismatched. The legacy 0.8125 was a best-epoch artefact on top of an impossible task.

### 17.4 Which claims survive this audit

| Claim | Verdict | Why |
|---|---|---|
| Perception (hub detection) 0.9700 ± 0.0322 / 0.6250 ± 0.0611 | **SAFE** | balanced splits [40,40]; probe confirms the label is recoverable from the pooled representation (0.9500) |
| Context-gated reversal 1.0000 / 1.0000 / 1.0000 | **SAFE** | splits balanced; a constant predictor maxes at **0.5312** averaged over both phases and cannot reach 1.0 on phase A *and* phase B, which carry opposite mappings |
| 2-back d'=4.4822, acc 0.9569 | **SAFE** | d' is bias-corrected: hit rate 1.0000 vs false-alarm rate 0.0820 are *separate*; a majority-class predictor has d'=0.0000 and accuracy 0.5233 |
| WCST 0.8333 | **SAFE** | chance and majority-class baseline are both 0.2500; the score is far above, and all 3 rule switches completed |
| Multi-cue XOR when solved (1.0000) | **SAFE** | XOR label is balanced by construction; the seeds at 1.0000 genuinely solve it |
| Long-delay memory | **NOT DEMONSTRATED** | equals the majority-class baseline on 5/5 seeds, and the label is provably unrecoverable from the mean-pooled representation |
| Adaptation (Stage 7-C model) | **NOT DEMONSTRATED** | equals the majority-class baseline on 5/5 seeds; retention is *below* it |
| Modular vs unified | **INCONCLUSIVE** | both architectures are the same trivial predictor on 15 of the 30 cells; the comparison never had discriminating power |

### 17.5 What this changes

The Stage 13 re-run already showed that most headline numbers were optimistic. This probe shows something stronger: **two of the four "cognitive capacities" were never measured at all.** The Cognitive Index averaged a real capability (perception) with two baseline artefacts (memory, adaptation) and one genuinely bimodal one (reasoning), and then compared two architectures on that average.

What survives is still substantial and worth building on:

1. **A spiking GNN + LMU hybrid can detect spatial structure** (perception), and does so on the real human connectome better than the legacy number suggested.
2. **Context-gated weight separation can learn a mapping, switch it, and retain the original with zero forgetting** — 15/15 synthetic runs at 1.0/1.0/1.0, on three topologies, and 4/5 perfect seeds on the real connectome. This is the program's strongest result and it is now structurally immune to the confound that undermines the others.
3. **A differentiable discrete slot buffer solves 2-back** (d'=4.48) where an LMU cannot (d'=0.00) — a clean demonstration that memory mechanisms are task-specific.
4. **WCST transfers**: the same weight-separation mechanism handles 3 rule switches at 0.8333.

What does not survive is the claim that the program has demonstrated four cognitive capacities, and the claim that modular beats unified.

### 17.6 The fix — implemented in Stage 14

Two changes were needed before any further capacity work:

1. **Report the majority-class baseline, not 0.5**, for every capacity, and require the held-out CI to exclude it. **Done** — every Stage 14 result carries its own split's baseline, and the verdict is computed against it.
2. **Make the memory task identifiable** — either use a permutation-invariant label, or replace mean pooling with a readout that preserves node identity. **Done** — Stage 14 introduces `identity-recall` (permutation-invariant label) and `positional` (node-identity-aware readout), plus an automatic identifiability gate so this class of defect cannot recur silently.

Stage 14 also found a **second** defect: the Stage 7-C / Stage 9 adaptation task gave phase A and phase B **bit-identical inputs with exactly opposite labels**, making it ill-posed. See §18.

*(Scripts: `prototypes/diagnose_majority_class_baseline.py`, `prototypes/probe_memory_task_identifiability.py`, `prototypes/probe_reversal_not_majority_class.py`, `prototypes/probe_remaining_claims.py`. Results: `prototypes/results/majority_class_baseline_diagnostic.json`.)*

---

## 18. Stage 14: Fixing the Benchmark, Not Just the Reporting

§17 identified the problem and proposed two fixes: report the majority-class baseline, and make the memory task identifiable. **Stage 14 implements them, and in doing so found a second, deeper defect.**

### 18.1 The identifiability gate

Nothing in the pipeline ever checked whether a task was *identifiable* — whether the label was even a function of what the architecture's representation can express. The task trains, produces a plausible number, and gets compared to 0.5. A broken benchmark and a working one look identical from the outside.

The gate has two parts:

**Part 1 — structural (model-free).** Randomly permute the node indices and recompute the label under the task's own definition. If the label changes, the task *requires* the architecture to carry node identity, and a permutation-invariant encoder cannot represent it at any level of training.

**Part 2 — probe (model-based).** Linearly (and via a small MLP) probe the model's own representation for the label. Two implementation details turned out to matter:
- **Feature scaling is required, not cosmetic.** Without it the probe collapses to the majority class even when the signal is plainly present (measured: 0.5000 unscaled vs 1.0000 scaled, same features).
- **A linear-only probe is too strict.** The architecture's readout is nonlinear (ReLU), so a label that is a nonlinear function of the representation — an XOR of a cue bit and a context bit — *is* expressible even though no linear probe can see it. The gate now runs both probes and takes the better one.

### 18.2 The second defect: the adaptation task was unlearnable by construction

While building the gate, the *phase-discriminability* check found something the Stage 13-E audit had missed.

The Stage 7-C / Stage 9 "adaptation" task generated phase A and phase B from the **same `seq` list**:

```python
features_A.append(torch.stack(seq))
targets_A.append(label_A)
label_B = 1 - label_A
features_B.append(torch.stack(seq))     # <-- the SAME seq
targets_B.append(label_B)
```

Verified: `torch.equal(features_A, features_B)` is **True**, and `(labels_B == 1 - labels_A).all()` is **True**. The model receives *exactly the same input* in both phases and must output *opposite labels*. No deterministic model can do that. The capacity was not merely unlearned — it was **ill-posed**.

This also explains the retention result: retention (0.4750, *below* the 0.5250 baseline) is what you get when the phase-B model is asked phase-A questions and has learned the flipped mapping.

The contrast with the working task is exact: `context_gated_hybrid.generate_reversal_data_with_context` sets a **context channel** (feature index 2, value 1.0 for mapping A and 0.0 for mapping B), so its phases *are* distinguishable. That is why the context-gated reversal reaches 1.0/1.0/1.0 and the Stage 7-C adaptation never could.

### 18.3 The fixes

**A corrected memory task (`identity-recall`).** The label is the cue's *channel*, not its position: permutation-invariant, so the existing mean-pooled encoder can express it. The cue is presented at t=0, held across the delay, and the model reports which channel it was.

**A corrected adaptation task (`contextual-recall`).** The context flag occupies its own feature channel, so the two phases are linearly separable in the input (probe separation accuracy 1.0000), and the label is the cue channel flipped by the context.

**Two readouts that differ in what they preserve:**
- `mean` — permutation-invariant: identifies cue *identity*, not cue *position*.
- `positional` — a learned node-identity embedding plus per-node **class logits** summed over nodes: identifies cue *position*. (Pooling the *features* before classifying destroys node identity just as thoroughly — score per node first, pool the logits second.) It also carries a nonlinear readout, matching the real context-gated architecture's nonlinear context mixing.

### 18.4 What the gate says about every task in the program

`prototypes/audit_all_task_identifiability.py`, using each task's *actual* architecture:

| task | probe | majority | verdict |
|---|---|---|---|
| memory (legacy) | 0.5750 | 0.5750 | **UNIDENTIFIABLE** (no node-identity mechanism) |
| perception (legacy) | 0.9125 | 0.5000 | IDENTIFIABLE |
| reasoning (legacy) | 1.0000 | 0.5500 | IDENTIFIABLE |
| adaptation (legacy) | 0.5000 | 0.5000 | **UNIDENTIFIABLE** (probe at baseline) |
| reversal phase A (legacy) | 1.0000 | 0.5000 | IDENTIFIABLE |
| identity-recall [mean] | 1.0000 | 0.5000 | IDENTIFIABLE |
| identity-recall [positional] | 1.0000 | 0.5000 | IDENTIFIABLE |
| position-recall [mean] | 0.5750 | 0.5750 | **UNIDENTIFIABLE** (no node-identity mechanism) |
| position-recall [positional] | 0.5750 | 0.5750 | IDENTIFIABLE (needs learned node identity) |

And the phase check:

| paired-phase task | phase separation | verdict |
|---|---|---|
| adaptation (legacy) | **identical inputs**, exactly opposite labels | **FATAL** |
| context_gated reversal | probe separates phases at 1.0000 | OK |
| contextual-recall (new) | probe separates phases at 1.0000 | OK |

### 18.5 The result: the memory and adaptation capacities *are* demonstrated

Stage 14, 5 seeds, held-out, scored against each split's own majority-class baseline:

| task | readout | held-out (95% CI) | majority baseline | verdict |
|---|---|---|---|---|
| identity-recall | mean | **1.0000 ± 0.0000** | 0.5400 ± 0.0471 | ABOVE baseline |
| identity-recall | positional | **1.0000 ± 0.0000** | 0.5400 ± 0.0471 | ABOVE baseline |
| contextual-recall | positional | **1.0000 ± 0.0000** | 0.5250 ± 0.0310 | ABOVE baseline |
| contextual-recall | mean | — | 0.5000 | UNIDENTIFIABLE (probe 0.3750) |
| position-recall | mean | — | 0.5750 | UNIDENTIFIABLE (no node-identity mechanism) |
| position-recall | positional | 0.7250 ± 0.3135 | 0.5350 ± 0.0416 | **bimodal** (2/5 seeds solve it) |

Per seed:

| task | readout | s42 | s43 | s44 | s45 | s46 |
|---|---|---|---|---|---|---|
| identity-recall | mean | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| identity-recall | positional | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| contextual-recall | positional | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| position-recall | positional | 0.5750 | **1.0000** | 0.5000 | 0.5500 | **1.0000** |

This is the resolution. The program **does** have working memory and adaptation capabilities; the old benchmarks simply asked questions the architectures could not hear. The fix was to the *benchmark*, not the architecture: the existing GNN+LMU encoder already had the capability, and the legacy 0.8125 was a best-epoch artefact on top of an impossible task.

**The three distinctions the gate makes, all real and all different:**

| | meaning | example |
|---|---|---|
| **unidentifiable** | the label is not a function of the representation — no training can help | legacy memory task under a mean-pooled encoder |
| **ill-posed** | the task contradicts itself — identical inputs, opposite labels | legacy adaptation task |
| **bimodal** | the label *is* expressible, but optimisation either escapes initialisation immediately or not at all | position-recall under the positional readout |

`position-recall` is the third case, and it is the same pattern the legacy XOR task showed. Seeds 43 and 46 solve it perfectly (validation reaches 1.0000 at epochs 9 and 23); seeds 42, 44 and 45 never improve on validation at all, so the selected checkpoint is the initialisation (`val @ep0`) and the held-out score is the baseline. The wide CI (0.7250 ± 0.3135) is the arithmetic consequence of that bimodality, not noise — the mean is not a meaningful description of this task and the per-seed values are the result.

Getting there required the readout change described in §18.6: with a plain **sum** over per-node logits, all five seeds stayed at the baseline (the 29 non-cue nodes swamp the cue's evidence). With a **softmax attention** over a per-node cue detector, the model can route the answer through the cue node — and 2 of 5 seeds then solve the task outright. That the other 3 seeds still fail is an optimisation-bistability result, not a representation result: the structural gate confirms the architecture *can* express the label.

### 18.6 A genuine architectural finding — and a correction

The contextual task separates the Stage 14 readouts:

| readout | probe | verdict |
|---|---|---|
| mean | 0.3750 | **NOT identifiable** |
| positional | 1.0000 | IDENTIFIABLE, and held-out 1.0000 ± 0.0000 |

The first explanation for this was that "the context signal enters at *every* timestep and swamps the decayed cue bit in the LMU, so only the per-node path preserves it". **Stage 15 falsified that explanation.** The unified architecture is *also* mean-pooled, yet it solves contextual-recall at 1.0000 on all 5 seeds.

Decomposing the decision representation of all three models (`prototypes/probe_cue_trace_mechanism.py`):

| model | representation | linear probe | MLP probe |
|---|---|---|---|
| Stage 14 MeanPoolModel | cat[mean-pool (64), LMU memory (8)] | 0.3750 | 0.3750 |
| Stage 14 PositionalModel | cat[mean-pool (64), LMU memory (8), attention-pooled per-node logits (2)] | 0.4250 | 1.0000 |
| Stage 8 Unified | cat[SiLIF spike state (64), LMU output (64)] | **1.0000** | 1.0000 |

And splitting the unified model's two channels:

| channel | linear probe | MLP probe |
|---|---|---|
| SiLIF spike state only | **1.0000** | 1.0000 |
| LMU output only | 0.3750 | 1.0000 |
| both (the actual readout input) | **1.0000** | 1.0000 |

**The corrected finding:** there are **two independent mechanisms** that carry a decaying cue trace to the readout, and they are not the same thing:

1. a **recurrent spiking state** (SiLIF) — the cue trace is present *linearly* in the spike channel;
2. a **per-node path with max-over-time** — the trace is present, but only *nonlinearly* (the label is an XOR, so a linear probe cannot see it).

The Stage 14 `MeanPoolModel` has **neither**: no recurrent nonlinearity between the GNN and the LMU, and no per-node path. Mean pooling is **not** the cause of its failure — the absence of any cue-trace mechanism is. The wrong explanation was caught only because the unified architecture was run on the same task, which is exactly what the gate exists to force.

*(This is the second time in this program that a correct-looking mechanism story was falsified by a counterexample: the first was the "chance = 0.5" baseline.)*

### 18.7 What this means for the program

The picture is now coherent:

- **Memory** — demonstrated, 1.0000 ± 0.0000 on an identifiable task. Previously "not demonstrated" only because the task was broken.
- **Adaptation** — demonstrated, 1.0000 ± 0.0000 on `contextual-recall`, whose phases are separable by construction, plus the context-gated architecture's 1.0/1.0/1.0 on 15/15 synthetic reversal runs.
- **Perception** — demonstrated, 0.9700 ± 0.0322 synthetic / 0.6250 ± 0.0611 real, on a task the gate confirms is identifiable.
- **Reasoning** — genuinely bimodal: the gate confirms the task is identifiable (probe 1.0000), so the failures are real optimisation failures, not measurement failures.
- **Position memory** — representable but not yet learned; an optimisation problem, now correctly labelled as one.
- **Modular vs unified** — resolved by Stage 15 (§19): *exactly equivalent* on every task both architectures can represent (5/5 exact ties on both comparable tasks), but the unified architecture is **structurally dead** on node-identity tasks. The difference is the representational envelope, not the score.

*(Scripts: `prototypes/stage14_identifiable_benchmark.py`, `prototypes/audit_all_task_identifiability.py`, `prototypes/probe_cue_trace_mechanism.py`, `tests/test_identifiability.py` (16 tests).)*

---

## 19. Stage 15: Modular vs Unified, on the Identifiable Benchmark

Stage 13-D compared the two architectures on the **old** benchmark and found them statistically indistinguishable. Stage 13-E then explained why: on 19 of 30 cells **both architectures simply equalled the majority-class baseline**, so they were the *same trivial predictor* and their agreement was never evidence of architectural equivalence.

Stage 15 re-runs the comparison where it can actually mean something: on tasks the gate has **proven** are identifiable, with the gate applied to **each arm separately**, so no accuracy is ever reported for a task an arm cannot represent.

### 19.1 The arms

Both arms share the *same* training code (`train_select` / `eval_split` from Stage 14), the same data, the same splits and the same seeds. Only the architecture differs.

| | modular | unified |
|---|---|---|
| model | Stage 14 `PositionalModel` | Stage 8 `UnifiedNeuralArchitecture` |
| spatial | GNN + learned node-identity embedding | GNN (mean-pooled) |
| per-node path | per-node class logits + per-node cue detector with softmax attention | none |
| temporal | LMU | **SiLIF recurrent spiking state** + LMU |
| readout | nonlinear, over cat[pool, memory, per-node logits] | nonlinear, over cat[SiLIF spike, LMU output] |
| parameters | one shared space, but with a dedicated node-identity mechanism | one shared parameter space, trained end-to-end via BPTT |

### 19.2 Results (5 seeds, held-out, 60/20/20 split, validation-selected checkpoint, test touched once)

| task | modular | unified |
|---|---|---|
| identity-recall | **1.0000 ± 0.0000** (majority 0.5400 ± 0.0471) | **1.0000 ± 0.0000** (majority 0.5400 ± 0.0471) |
| contextual-recall | **1.0000 ± 0.0000** (majority 0.5250 ± 0.0310) | **1.0000 ± 0.0000** (majority 0.5250 ± 0.0310) |
| position-recall | 0.7250 ± 0.3135 (majority 0.5350 ± 0.0416) | **UNIDENTIFIABLE — no node-identity mechanism** |

Paired per-seed difference (unified − modular), the correct statistic:

| task | paired difference | result |
|---|---|---|
| identity-recall | **+0.0000 ± 0.0000** (5 ties) | exact tie |
| contextual-recall | **+0.0000 ± 0.0000** (5 ties) | exact tie |
| position-recall | no paired comparison | unified arm structurally excluded |

Structural coverage:

| arm | identifiable | excluded |
|---|---|---|
| modular | identity-recall, contextual-recall, position-recall | — |
| unified | identity-recall, contextual-recall | **position-recall** |

**The modular arm reproduces the Stage 14 numbers exactly** (identity 1.0000/0.5400, contextual 1.0000/0.5250, position 0.7250 ± 0.3135, per-seed values identical), so the harness is self-checking: had Stage 15's modular numbers drifted, something would have been wrong.

### 19.3 The conclusion, stated precisely

This is **not** Stage 13-D's "the architectures are the same". It is a sharper and more useful statement:

> **On the tasks both architectures can represent, they are exactly equivalent — 5 exact ties out of 5 seeds on both. The difference is in the representational envelope, not in the score.** The unified architecture is *structurally dead* on position-recall: its GNN ends in `h.mean(dim=1)` and it has no per-node path, so no amount of training could make it answer "which half of the ring is the cue in". The modular architecture can attempt it, and solves it outright on 2 of 5 seeds.

This is exactly the evidence the reviewer asked for, and it is *not* the evidence the program originally claimed. The original claim was "modular scores higher than unified" (legacy gap +0.1875), which was an artefact of one lucky best-epoch on the reasoning column. The real, defensible claim is:

> **Modular integration extends the set of tasks the system can express at all.** It does not score higher on the tasks both can do.

### 19.4 What this changes for the design recommendation

The reviewer's Option A (modular) is now supported — but by a *different and stronger* argument than the program previously made:

- **Not** because modular scores higher (it does not; the paired difference is exactly 0.0000 on every comparable task).
- **Because** a single unified parameter space with a single mean-pooled readout is *provably* unable to express node-identity tasks, while a modular design can add that capability without abandoning the parts that already work.

The practical corollary is concrete: **if the SIR integration needs spatial/topological memory (which a human connectome strongly suggests), a purely unified architecture cannot deliver it** — not because it trains badly, but because its readout cannot represent the answer. The modular design is the one that *can* be extended to cover it.

### 19.5 The correction this stage forced

Stage 15 also **falsified a mechanism claim** made in §18.6 — that the contextual task was unidentifiable for mean-pooled architectures because the context signal swamps the cue bit in the LMU. The unified architecture is mean-pooled and solves it at 1.0000. The decomposition in §18.6 shows the real mechanism: the cue trace needs *some* carrier, and there are two independent ones (a recurrent spiking state, or a per-node path with max-over-time). The Stage 14 `MeanPoolModel` has neither.

This is worth stating plainly because it is a methodological lesson, not a footnote: **a plausible mechanism story survived a full audit, a full re-run and a report rewrite, and was only killed by running a second architecture on the same task.**

*(Scripts: `prototypes/stage15_modular_vs_unified_identifiable.py`, `prototypes/build_stage15_comparison.py`. Results: `prototypes/results/stage15_modular_vs_unified_summary.json`, `stage15_modular_p1.json`, `stage15_modular_p2.json`, `stage15_unified.json`.)*

---

## 20. The ALS ↔ Icarus Adapter

§19 established *why* a modular integration is the right design: the two architectures are functionally equivalent on what they share, and the modular one covers strictly more of the task space. This section builds the adapter that realises it — as a **separate integration module**, with **neither external repository modified**.

Full contract: [`ALS_ICARUS_ADAPTER.md`](ALS_ICARUS_ADAPTER.md). Code: `src/integration/`.

### 20.1 Why a separate module, and why Protocols

`src/strategies/` contains strategies that **merge** the two paradigms into one parameter space. The adapter does the opposite: it keeps the two architectures **separate** and puts a translation layer between them.

It reaches them only through `typing.Protocol` (structural typing), so **no inheritance, no imports from the external repositories, and no patches to either core**. Any object with the right members satisfies the contract.

| side | required members |
|---|---|
| `ALSSubstrate` | `dt`, `als_step(graph, state) -> (ALSFrame, state)`, `parameters()`, `named_parameters()` |
| `IcarusSubstrate` | `dt`, `num_neurons`, `icarus_step(drive, state) -> (IcarusFrame, state)`, `parameters()`, `named_parameters()` |

### 20.2 The five questions, answered

**How does ALS send information to Icarus?** `ALSFrame.node_features` `[B,N,F]` → `DriveEncoder` → a **per-neuron drive** `[B,M]`. Never pooled: Stage 15 measured that a mean-pooled representation is invariant to a rotation that flips the label on 100 % of samples, so pooling at the boundary would destroy the node identity the integration exists to carry. When `N ≠ M`, an explicit learnable **correspondence matrix** `[N,M]` maps nodes to neurons, initialised as a one-to-one bijection.
*Measured:* a signal at ALS node 3 changes **only** Icarus neuron 3's drive — max change elsewhere **0.000e+00**.

**How does Icarus return neural activity and state?** `IcarusFrame` carries `spikes` `[B,M]`, `membrane` `[B,M]`, and `spiking_state` — Icarus's own state, which the adapter never inspects or mutates.

**How is information represented across both?** Two distinct representations bridged by two learned codecs: ALS side continuous dense (node-level + graph-level), Icarus side binary spikes + continuous membrane. Neither side is forced into the other's representation.

**How does each subsystem handle timing?** `TimingContract` exposes **two inverse ratios** because the relationship can go either way: `als_steps_per_bin` and `icarus_bins_per_als_step`. A general time accumulator handles both regimes — ALS faster ⇒ several ALS steps reduce to one drive and Icarus advances once; ALS slower ⇒ one drive is held and Icarus advances several times. Neither substrate's clock is silently changed.
*Measured:* ALS 10 ms / Icarus 1 ms → 10 bins per ALS step; ALS 1 ms / Icarus 10 ms → 10 ALS steps per bin, one Icarus advance.

**How are learning updates coordinated?** Two structural layers. `OwnershipRegistry` gives every parameter **exactly one owner** (ALS global BPTT / Icarus local plasticity / frozen) and **raises** on a double claim — a conflict cannot be set up, not merely detected. `UpdateArbiter` sequences global-then-local and applies local deltas only to parameters they own; a local update aimed at an ALS-owned parameter **raises** rather than clobbering the global update.
*Measured:* the local update changes the Icarus parameter by exactly the submitted delta; the same update aimed at an ALS parameter is **blocked**; the ALS parameter is untouched.

### 20.3 Shared state and memory coordination

| question | answer | enforced how |
|---|---|---|
| Should Icarus provide activity patterns to ALS? | **Yes**, independently switchable | per-node features `[B,N,F_act]`, delivered on a **separate input port** (`metadata['icarus_activity']`), *not* concatenated — so **ALS's input width never changes** and ALS need not be modified |
| Should ALS provide context to Icarus? | **Yes**, independently switchable | ALS's graph context drives the per-neuron drive current |
| Should both maintain independent memories? | **Yes** | the adapter owns **no substrate memory**; `SharedStateBus` is **one-way** (substrates read, never written to) |
| How are conflicting updates prevented? | **structurally** | ownership registry (construction) + update arbiter (step) |
| Activation vs knowledge? | **explicitly separated** | `SharedSignal.lifetime` is `transient` (activation, expires at the bin) or `persistent` (knowledge, survives) |

*Measured:* a spike at Icarus neuron 5 changes **only** ALS node 5's activity; ALS's own state evolution is **bit-identical** with and without the adapter (max difference **0.000e+00**); after 12 steps the transient view is **empty** while the persistent view holds the consolidated signals and the ledger holds exactly one entry per signal.

`ConsolidationPolicy` decides when an activation becomes knowledge: it requires **consecutive agreement** (cosine ≥ `min_agreement` over `min_consecutive` bins) and optionally a supervision signal, and fires **once per consensus episode** — a continuing consensus does not re-consolidate every bin, but a broken-and-re-established one can, because the knowledge genuinely changed. The ledger therefore contains **knowledge only**, never activation.

### 20.4 Verification

| artefact | content |
|---|---|
| `tests/test_als_icarus_adapter.py` | **30 contract tests** — per-neuron drive, per-node activity, no leakage, both clock regimes, ownership conflicts, consolidation semantics, separate memories |
| `prototypes/demo_als_icarus_adapter.py` | **12 end-to-end measurements**, all passing |
| `src/verification.py` | 6 new framework checks (10 → **16**) |
| full suite | **79 pytest**, all passing |

### 20.5 What is deliberately not in it

- **No merging into one parameter space** — Stage 15 showed a unified space with a mean-pooled readout is structurally blind to node-identity tasks.
- **No modification of either external repository.**
- **No anatomical mapping.** The correspondence matrix is a learnable parameter initialised as a bijection; wiring in the real human-connectome or Drosophila anatomy is the next piece of work.
- **No decision about what ALS does with the activity** — the adapter delivers it on a separate port; that is ALS's business.

---

## 21. Review Response: The Validation Programme and the Ablation

This section answers the review that followed §20. It adds the validation
programme the reviewer asked for **before** the real substrates are
connected, and the ablation that tests whether the integration produces
useful effects rather than merely permitting communication.

### 21.1 The three bugs, shown

The reviewer asked to see the three bugs the tests caught. They were caught
during development and fixed before the adapter was committed, so the
broken code exists only in `prototypes/reproduce_three_bugs.py`, which
re-introduces each one, captures the **actual pytest failure output**,
restores the tree from git, and verifies it is byte-identical to HEAD.

| bug | what it actually was | consequence | guard |
|---|---|---|---|
| **1** | `steps_per_bin` was rounded to an int and **clamped to ≥ 1** | the legitimate ratio 0.1 (ALS slower than Icarus) was rewritten to 1, so the spiking substrate ran **10× too slow**; *and the test asserted the wrong value*, so it would have "passed" once the code was bent to match it | `test_timing_contract_derives_both_ratios` |
| **2** | the cross-system channel was **concatenated** onto `node_features` | any ALS with a fixed input width died with `addmm: mat1 and mat2 shapes cannot be multiplied (24x48 and 16x64)` — i.e. the adapter **required a change to ALS**, which the design constraint forbids | `test_als_features_are_untouched_when_activity_is_attached` |
| **3** | the correspondence was a **uniform mixture** (`softmax` over the wrong axis) | every neuron's activity leaked into every node — the Stage 15 pooling failure in disguise, passing every shape check while destroying the signal | `test_activity_is_per_node_not_pooled` |

`prototypes/mutation_test_adapter_guards.py` proves all four guards are
**live**: re-introducing each bug makes its test fail.

### 21.2 The four qualifications, addressed

| qualification | what changed |
|---|---|
| **(a)** structural typing verifies *interface*, not *semantic* compatibility | `validate_als_substrate` / `validate_icarus_substrate` check `dt`, rank, node count and neuron count at runtime, and **probe on a deep copy** so validating a substrate does not perturb it. The adapter also checks every frame it receives **live**. |
| **(b)** a rectangular matrix cannot be a bijection over both populations | `CorrespondenceContract` defines the leftovers: `min(N,M)` one-to-one pairs, and independent `zero` / `redistribute` policies for unmatched nodes and unmatched neurons. Reported in `describe()`. |
| **(c)** the timing contract must specify sampling, drive validity and boundary accumulation | `TimingContract.semantics()` states all three explicitly and `describe()` records them in every run log. One numerical defect fixed (a negative residual of `-4.3e-18` left by float subtraction, which could let the clock drift backwards). The float-safe bin counting is **defensive hardening, not a bug fix** — see §21.6. |
| **(d)** consensus is not correctness | `SharedSignal` gains **provenance** and **confidence**; `ConsolidationPolicy` gains `min_confidence` and **contradiction detection**; the ledger records **why** each signal was considered reliable. A contradiction flag is **per-name** and survives re-consolidation — a fresh consensus cannot quietly bury a dispute. |

### 21.3 Priorities 1–5

| priority | status |
|---|---|
| 1. Real ALS contract test | **EXECUTED 2026-11-06** (`prototypes/real_substrate_readiness_probe.py`). The real ALS passes the protocol validator behind a shim; the adapter drives it end to end; gradients reach 21/21 real ALS parameters. |
| 2. Real Icarus contract test | **EXECUTED 2026-11-06. FAILS.** The real Icarus cannot be driven in bins (10 ms in one call → 3 spikes; two 5 ms calls → 6 spikes), accepts only 3 population rates, and has no state carry. Requirements documented in `requirements/REQUIREMENTS_FOR_ICARUS_AGENT.md`. |
| 3. Timing stress | **done** — 8 clock pairs incl. exact, inexact, equal and 1000:1; residual carry-forward; drive validity observed with a recording substrate |
| 4. State isolation | **done** |
| 5. Long duration | **done** — 2000 steps, no drift, no synchronisation error |

### 21.4 The ablation — and five bugs in the harness itself

The ablation is the reviewer's sharpest question: *is the integration
producing useful effects, or merely allowing the two systems to
communicate?* Answering it required fixing the ablation, and the fixes
are more informative than the result.

**Bug A — the task was solvable by one subsystem.** At delay 5,
ALS-alone scored **1.0000**. The ablation could not discriminate anything.
Fixed by measuring the two substrates' **memory horizons first** and
choosing a delay in the window where they differ.

**Bug B — the weaker subsystem's memory never decayed.** The cue lived in
a separate, non-decaying slot, so the ALS held it perfectly across any
delay and the spiking substrate had nothing to add. The cue now lives *in*
the exponential-forgetting memory (0.69/step). Measured: ALS-alone scores
**0.8864 at delay 5** and **0.4773 at delay 30** — it can do the task over
a short delay and genuinely cannot bridge the long one.

**Bug C — the reverse arm was identical to ALS-alone by construction.**
The activity was set on the substrate but the model was called directly,
so the port was never read. Visible as per-seed scores **exactly equal** to
ALS-alone on all 5 seeds — a bug signature, not a finding. The ALS now
reads the activity from the adapter's own input port.

**Bug D — the adapter's codecs were never trained.** `adapter.parameters()`
was not in the optimiser, so the drive was a **random projection** — and a
random projection of the node features mixes the cue with the context,
because the context flag is in the same channels. Measured: the cue's class
separation in the drive was **0.23** against a within-class spread driven
by the context flag, giving 50 % nearest-centroid accuracy. With the
codecs in the optimiser, the arms learn.

**Bug E — the activity channel carried only the recent drive.** A spiking
substrate's value as a memory substrate is that it **accumulates**. The
cue's class separation in the instantaneous membrane was **2.67** against
a within-class standard deviation of **24.3** — a signal-to-noise ratio of
about 0.1. `IcarusFrame` now carries an optional **`trace`**: the
substrate's accumulated integration, reported alongside the spikes and the
membrane, and read by the activity encoder.

Two further design decisions were changed on the same evidence:

- **The cue is global, not at a random node.** With the cue at a random
  node, a fixed readout could not know which neuron to read and
  mean-pooling destroyed it; every arm sat at baseline for a reason
  unrelated to the channel under test.
- **The context reaches Icarus through the shared bus**, not by a direct
  call — otherwise the forward channel was never really being tested.

**The regime is measured, not assumed.** Spiking trace norm at the
response step:

| delay | leak 0.85 | 0.95 | 0.98 | 0.995 | 0.999 |
|---|---|---|---|---|---|
| 10 | 1.83 | 13.8 | 20.7 | 24.9 | 26.2 |
| 30 | 0.025 | 0.152 | 0.125 | **3.48** | **5.85** |
| 60 | 0.0002 | 0.033 | 0.068 | 0.388 | 0.812 |

The ALS's continuous memory (0.69/step) is gone by delay 30; the spiking
trace survives only at leak ≥ 0.995. The ablation runs at **delay 30,
leak 0.995** — the only window where the hybrid can help.

### 21.5 The ablation result

**5 seeds, 100 samples, 25 epochs, delay 30, leak 0.995, majority baseline
0.5273.** Paired per-seed differences, 95 % CI.

| arm | held-out | seeds above baseline | per seed |
|---|---|---|---|
| ALS alone | 0.5191 ± 0.0862 | 2/5 | 0.545, 0.409, 0.500, 0.591, 0.550 |
| Icarus alone | 0.5273 ± 0.0309 | 0/5 | 0.545, 0.545, 0.500, 0.545, 0.500 |
| forward only | 0.5755 ± 0.1386 | 2/5 | 0.455, 0.727, 0.500, 0.545, 0.650 |
| **reverse only** | **0.7364 ± 0.2473** | 3/5 | 0.545, 0.545, 0.727, 0.864, **1.000** |
| **bidirectional** | **0.7364 ± 0.2473** | 3/5 | 0.545, 0.545, 0.727, 0.864, **1.000** |
| **bidirectional + consolidation** | **0.7364 ± 0.2473** | 3/5 | 0.545, 0.545, 0.727, 0.864, **1.000** |

| comparison | paired difference | W/L/T | verdict |
|---|---|---|---|
| **bidirectional − ALS alone** | **+0.2173 ± 0.2069** | **4/0/1** | **SIGNIFICANT** (CI excludes zero) |
| bidirectional − Icarus alone | +0.2091 ± 0.2665 | 3/0/2 | not significant (CI spans zero) |
| ALS alone − forward only | +0.0564 ± 0.2018 | 2/2/1 | not significant |
| consolidation − bidirectional | +0.0000 ± 0.0000 | 0/0/5 | no effect |

**What this establishes.**

1. **The integration produces a useful effect.** The integrated arms beat
   ALS-alone by **+0.2173 ± 0.2069, 4 wins / 0 losses / 1 tie** — the CI
   excludes zero, and the integrated arm is *never worse* on any seed.
   The mechanism is the one the architecture was designed around: the
   **reverse channel (Icarus → ALS) supplies the long-horizon memory**
   that ALS's decaying continuous state cannot provide.
2. **The benefit comes entirely from the reverse channel.** Forward-only
   is *not* significantly better than ALS-alone. Bidirectional is
   *identical* to reverse-only on all 5 seeds — legitimately, because in
   the reverse arm the ALS makes the decision, so the context the Icarus
   receives never enters the answer.
3. **Consolidation adds nothing measurable here** — 5/5 exact ties. The
   task has no repeated-consensus structure for consolidation to exploit.
   That is a null about *this task*, not about consolidation.

**What it does not establish — stated plainly.**

- **The effect is not uniform.** Two of the five integrated seeds stayed
  exactly at baseline, and the improvement grows monotonically across
  seeds (0.545, 0.545, 0.727, 0.864, 1.000). The CI is wide
  (± 0.2069). This is a real effect that is **not yet robust**.
- The difference from Icarus-alone is *not* significant (CI spans zero).
- This is a **toy task with toy substrates**. It tests whether the
  integration *can* produce a benefit; it does not establish that it
  will, for the real ALS and Icarus, on a real cognitive workload.

**Why the substrate and task had to be fixed first.** The first ablation
runs were uninformative, and the five harness bugs above are the reason:
the task was solvable by ALS alone (1.0000 at delay 5); the ALS's memory
never decayed; the reverse arm was identical to ALS-alone *by
construction*; the adapter's codecs were never trained, so the drive was
a random projection; and the activity channel carried only the recent
drive rather than the substrate's accumulated trace. A null from an
unfixed harness is not evidence of anything.

A separate **decisive diagnostic**: at **delay 5**, where the signal is
strong, reverse-only and bidirectional both score **1.0000** on 2/2 seeds
while ALS-alone scores 0.8864. The channel works; the delay-30 result is
about the memory horizon, not about broken wiring.

Results: `prototypes/results/ablation_als_icarus_merged.json`.

### 21.6 Addressing the two caveats

The first ablation result had two caveats: **the effect was not robust**
(two of five seeds sat at baseline, the improvement grew monotonically
across seeds, and the CI was wide), and **it was not significant against
Icarus-alone**. Both are addressed below, and addressing them turned up
more than it fixed.

#### 21.6.1 The per-seed pattern was a signature, not noise

The integrated arms scored 0.545, 0.545, 0.727, 0.864, 1.000 across
seeds 42–46. A monotone sequence like that has probability ≈1/120 under a
random null — it was a **signature**, and the first thing to check was
what it pointed at.

`prototypes/ablation_diagnose.py` tested three candidate explanations:

| candidate | test | verdict |
|---|---|---|
| the split is harder | correlate per-seed accuracy with class balance, per-cell training counts, and split size | **rejected** — the (cue × context) cells are all well populated (min 9–12) and n_train varies by 1 |
| the data is unlucky | vary the data/split seed with the initialisation fixed | superseded by the next row |
| an optimisation failure | compare TRAIN accuracy with TEST accuracy | **confirmed** — train accuracy was **also** at baseline (0.5763, 0.4576): the model was not fitting the *training* set |

The model was not failing to generalise. It was failing to **learn**.
That is a fixable problem, and fixing it is a completely different act
from changing the claim.

#### 21.6.2 The cause: too few gradient updates

The cause was found by a change made for a different reason. The
per-sample protocol cost **80,000 adapter calls per run** (32 steps × 100
samples × 25 epochs), which made n=15 seeds with 3 restarts unaffordable.
Batching the forward pass cut that by ~25× — but it also cut the **number
of gradient updates** from ~1,475 per run to **75**, and 75 updates is not
enough to learn a 2×2 conditional across a 30-step delay.

The fix was to keep the batched forward pass and restore the updates with
a **training minibatch of 8** (~8 updates/epoch) plus a longer schedule
(60 epochs). Measured on the two previously-failing seeds:

| protocol | seed 42 | seed 43 |
|---|---|---|
| batch 25, 25 epochs (75 updates) | 0.5455, train 0.5763 | 0.4545, train 0.4576 |
| **minibatch 8, 60 epochs** | **0.7727**, train 0.7966 | **0.8182**, train 0.7458 |

Batching is mathematically equivalent here — the ALS's memory, the
Icarus's neurons and the adapter's bus are all independent along the
batch dimension — so this is the same computation with the Python
per-call overhead amortised, not an approximation.

**Restarts.** Each seed is now run with **3 independent initialisations**,
the best kept by validation accuracy, and the number of restarts that beat
the baseline *on their own* is recorded. This separates "the architecture
cannot solve this" from "this initialisation did not find it" — two
claims that look identical in a single run.

#### 21.6.3 The mechanism controls — and a control that was itself broken

The claim was causal: *the benefit comes from the spiking substrate's
accumulated trace supplying a memory horizon that ALS's decaying
continuous state lacks*. A score comparison cannot establish that, so
three controls were added, each removing one part of the mechanism while
leaving everything else identical:

| control | what it removes | prediction if the claim is right |
|---|---|---|
| `reverse_only_lowleak` | the spiking substrate's memory horizon (leak 0.85 → its trace decays to a norm of 0.025 by delay 30, vs 3.48 at 0.995) | the benefit **vanishes** |
| `reverse_only_notrace` | the explicit `trace` field on the frame — the activity channel carries only the recent drive | tests whether the *explicit* trace is the carrier, or the membrane |
| `als_alone_longmemory` | nothing from the ALS — instead it gives the **ALS alone** the spiking substrate's forgetting factor (sigmoid(5.29) = 0.995/step) | the integration becomes **redundant**: bidirectional ≈ long-memory ALS |

**The first control was itself broken, and the fact that it scored 1.0000
is how that was found.** `trace_decay` was hard-coded at 0.995,
independent of the membrane `leak`, so `reverse_only_lowleak` shortened
the membrane but left the trace bridging delay 30 untouched — the control
had not removed the mechanism at all. It now reports "the trace decays to
0.025 at delay 30", which is what it claims, and with that corrected the
control behaves exactly as predicted: **the benefit vanishes** (0.5455,
train 0.5763 — identical to ALS-alone).

That is worth stating plainly: a control that "fails" is only evidence if
it is known to remove the thing it claims to remove. The first version
of this control would have supported the conclusion "the trace is not the
mechanism", and that conclusion would have been an artefact of a broken
control.

#### 21.6.4 The equivalence test, and the bug it caught

Batching the forward pass is only legitimate if it is **mathematically
equivalent** to the per-sample loop. That is a claim, and claims get
tested: `tests/test_ablation_batching_equivalence.py` runs the ALS, the
Icarus and the **adapter** both ways and compares the activity, the trace
and the readout.

**The test failed, and it found a real bug.** The ALS's context reading
used a batch-wide predicate:

```python
if float(graph.node_features[..., 3].abs().sum()) > 0:
```

In a batch containing any context-B sample that sum is positive, so
*every* sample read the context embedding — including the context-A
samples, whose flag is 0.0. The per-sample protocol instead fell back to
the memory for a context-A sample. The two protocols were computing
**different functions**.

The diagnosis localised it precisely: the ALS's memory differed by
`0.0e+00` and the encoded features by `0.0e+00`, but the **readout**
differed by `7.5e-03`. Only the output path was affected — exactly where
the batch-wide predicate sat.

The fix is also the correct semantics: the context channel is **present**
in every input (its value is 0.0 for context A and 1.0 for context B), so
it should always be read, per sample. A flag of 0.0 means *"context A"*,
not *"no context"*.

After the fix all three equivalence tests pass, and the comparison is
exact (activity, trace and readout agree to 1e-5). The protocol-v2
results computed before the fix are archived under
`prototypes/results/protocol_v2_precontextfix/` and are **not** merged
with the corrected run.

#### 21.6.5 Protocol v2

The v1 results are archived under `prototypes/results/protocol_v1/` — the
protocol changed, so the two sets are not comparable and must not be
silently merged.

- **15 seeds** (was 5), **3 restarts per seed** (was 1), **60 epochs**
  (was 25), **training minibatch 8** (was 1 sample).
- **8 arms**: the six canonical ones plus three mechanism controls.
- Every arm is scored against **its own split's majority-class
  baseline**, and **paired** per-seed differences with a 95 % CI and
  win/loss/tie counts are reported.
- **Train accuracy is now recorded**, so a future run can distinguish an
  optimisation failure from a generalisation failure without repeating
  this diagnosis.

### 21.7 The corrected result

**Protocol v2: 12 seeds for the ALS-only arms, 6 paired seeds for the
adapter arms, 3 restarts per seed, 100 samples, 60 epochs, training
minibatch 8, delay 30, leak 0.995.** The b-shards were stopped early to
fit the host's throughput, so the paired seed set is 42–47; the wider
statistics below are therefore the *conservative* reading.

| arm | held-out | train | seeds above baseline | restarts above |
|---|---|---|---|---|
| ALS alone | 0.5072 ± 0.0498 | 0.5556 | 2/12 | 4/36 |
| Icarus alone | 0.5348 ± 0.0220 | 0.5472 | 0/12 | 0/36 |
| forward only | 0.6492 ± 0.2329 | 0.7046 | 3/6 | 4/18 |
| **reverse only** | **0.8205 ± 0.2130** | 0.8113 | **5/6** | 13/18 |
| **bidirectional** | **0.8205 ± 0.2130** | 0.8113 | **5/6** | 13/18 |
| **bidirectional + consolidation** | **0.8205 ± 0.2130** | 0.8113 | **5/6** | 13/18 |
| *control:* reverse, low leak | 0.5303 ± 0.0389 | 0.5494 | 1/6 | 4/18 |
| *control:* reverse, no trace field | 0.8258 ± 0.2077 | 0.7994 | 5/6 | 13/18 |
| *control:* ALS alone, long memory | 0.6515 ± 0.1018 | 0.7174 | 7/12 | 15/36 |

**The two caveats, addressed.**

| comparison | v1 | **v2** |
|---|---|---|
| bidirectional − ALS alone | +0.2173 ± 0.2069, 4W/0L/1T, significant | **+0.3129 ± 0.2264, 5W/0L/1T, significant** |
| bidirectional − Icarus alone | +0.2091 ± 0.2665, 3W/0L/2T, **not significant** | **+0.2977 ± 0.1949, 5W/0L/1T, SIGNIFICANT** |
| seeds above baseline (integrated) | 3/5 | **5/6, with 0 losses** |

The second caveat is closed: the integration is now significantly better
than **both** single systems, and on the paired seeds it is **never
worse** than ALS-alone. The first caveat's cause was an optimisation
failure (§21.6.2) and it is fixed; the integrated arm's **training**
accuracy (0.8113) now tracks its held-out accuracy (0.8205), which is
the signature of a model that is actually fitting the task rather than
one that got lucky.

**The mechanism is now established causally, not just consistently.**

| control | result | reading |
|---|---|---|
| **shorten the spiking substrate's horizon** (leak 0.85) | reverse − control = **+0.2902 ± 0.1948, 5W/0L/1T, significant**; the control falls to **0.5303**, i.e. ALS-alone's level | the benefit **requires** the spiking substrate's long memory horizon |
| **remove the explicit `trace` field** | reverse − control = −0.0053 ± 0.2219, **not significant**; the control keeps the benefit (0.8258) | the **explicit trace field is not the carrier** — the substrate's *state* is |
| **give the ALS the same forgetting factor** (0.995/step) | reverse − control = +0.2295 ± 0.2620, 5W/1L/0T, CI marginally spans zero | the integration is **not redundant**: it beats an ALS given the same horizon |

This corrects the claim. It is not "the accumulated trace" that helps —
it is **the spiking substrate's long-horizon state**. The explicit `trace`
field was a useful engineering handle (without it the cue's class
separation in the membrane was 2.67 against a within-class sd of 24.3),
but the substrate's membrane accumulates too, and the benefit does not
depend on which of the two the adapter happens to read.

**What still does not hold.**

- **Consolidation adds nothing** — 6/6 exact ties with bidirectional. A
  null about *this task*, which has no repeated-consensus structure.
- **One seed of six still sits at baseline** (seed 44, 0.500).
- **The paired seed set is 6** for the adapter arms; the CIs are wide.
- **Toy substrates and a toy task.** This establishes that the
  integration *can* produce a significant benefit and that the mechanism
  is the memory horizon. It does not establish that it will for the real
  ALS and Icarus on a real workload.

Results: `prototypes/results/ablation_als_icarus_merged.json`.

### 21.7 A claim that was wrong, and corrected

An earlier draft of this section — and of an earlier commit message —
stated that *"0.01/0.001 is 9.999999999999998, so a naive `int()`
truncation advances Icarus nine times per 10 ms ALS step"*, and
described the float-safe bin counting as a bug fix.

**That was wrong, and the mutation harness caught it.** The single-step
ratio `0.01/0.001` is exactly `10.0` in IEEE double. And because the
consumed time is subtracted from the accumulator at every bin boundary,
the accumulator stays small, so accumulated drift does not occur:
measured **0 drift over 10,000 steps** with plain truncation.

The evidence that it was wrong is that the mutation harness **refused to
certify the guard**: removing the epsilon check broke *no* test. The
"BUG 4" mutation entry was removed, the code comment was corrected to say
what the check actually does, and this section was added.

What the check genuinely protects against is a clock pair whose ratio
lands just *below* an integer — for example an accumulated
`99.99999999999999` where the true count is 100 — and it truncates and
carries for genuinely inexact ratios such as 10 ms / 3 ms = 3.333….

**Why this is recorded rather than quietly edited:** the distinction
between *"I found a defect"* and *"I added a defensive check"* is the
same distinction the whole project rests on. A null from an instrument you
have not verified is not evidence. The one numerical defect that WAS real
— a negative residual of `-4.3e-18` left by float subtraction, which
could let the clock drift backwards — is fixed and guarded separately.
---

## 22. STAGE 16 / E0 — THE REAL ALS AND THE REAL PROJECT ICARUS

**The first result on real substrates.** Everything in §4–§21 was measured
on `ToyALS` and `ToyIcarus`. This section is not.

**Artefacts:** `prototypes/stage16_option_a_real.py`,
`prototypes/results/e0_task.json`, `e0_{arm}.json`, `e0_merged.json`,
`prototypes/verify_e0.py` (41 checks).

### 22.1 The task, and why the Icarus's part is a computation

Three world states, equally likely: `sugar_only`, `bitter_only`, `both`.
The label is **"the feeding circuit fires"**, and it is computed by the
connectome, not transcribed from the input.

Measured on the real substrate (120 real trials, 200 ms each, across the
Poisson noise):

| world state | MN9_L rate (Hz) | fires? |
|---|---|---|
| `sugar_only` | 75–90 (mean 84.7) | **yes** |
| `bitter_only` | 0 (always) | no |
| `both` | 30–40 (mean 32.9) | no |

The substrate's **own documented threshold** (`MN9_FIRE_HZ = 41.5 Hz`)
separates all three states with margin on both sides, and reproduces the
label with **100% agreement** over the 120 real trials. This is a genuine
conjunction with inhibition — the bitter GRN **suppresses** the
sugar-driven feeding response — and it is the connectome doing the work.

**What each system sees.** The ALS sees a *noisy bitter flag* and per-node
noise; it cannot see sugar, so its own representation cannot determine the
label. The Icarus sees the true sugar and bitter populations and computes
the conjunction. The two systems have **complementary representation** —
which is the premise the whole programme rests on.

### 22.2 The identifiability gate, passed

Before any result is read, the task is gated. **The gate and the arms are
evaluated on the SAME population** — the exact test split, with the same
split function and the same seed:

| probe | value |
|---|---|
| **baseline — majority-class rate of the TEST split** | **0.6923** |
| label from the ALS's own features — linear | **0.6538** |
| label from the ALS's own features — nonlinear | **0.5769** |
| label from the Icarus's readout count | **1.0000** |
| the substrate's own 41.5 Hz threshold reproduces the label | **1.0000 agreement** |

Both probes on the ALS's own features sit **below** the test split's
majority rate: the label is genuinely absent from that representation. A
hybrid gain here therefore cannot be the ALS reading a label that was in
its input all along. And the separation is the **substrate's** threshold,
not a fitted probe — the harness did not learn the classification.

**CORRECTION (2026-11-06, after technical review).** This section
originally reported a majority rate of **0.7167** next to the arms'
**0.6923**, and did not say why they differed. They were computed on
**different populations**: the gate used the whole 120-sample task
(86/34 → 86/120 = 0.7167) while the arms used the 26-sample test split
(18/8 → 18/26 = 0.6923). Neither number was wrong, but the report quoted
them side by side as though they were comparable, and they were not. A
reader comparing a 120-sample majority against a 26-sample one would be
drawing a conclusion the data does not support.

The gate has been re-run on the arms' own test split — fitted on
train+val, evaluated on the same 26 samples — and the table above is that
result. **The conclusion is unchanged**: the label is below the majority
rate from the ALS's own features (0.6538 linear, 0.5769 nonlinear) and
perfectly recoverable from the Icarus's readout (1.0000).

Artefact: `prototypes/e0_split_consistency.py` →
`prototypes/results/e0_split_consistency.json`, which records every
split's size, class counts and majority rate side by side.

| split | n | class counts | majority | used by |
|---|---|---|---|---|
| whole task | 120 | 86 / 34 | 0.716667 | the ORIGINAL gate |
| train | 71 | 51 / 20 | 0.718310 | training |
| validation | 23 | 17 / 6 | 0.739130 | checkpoint selection |
| **test** | **26** | **18 / 8** | **0.692308** | **the arms AND the corrected gate** |

### 22.3 The result

Held-out protocol: stratified train/validation/test, checkpoint selected on
validation, test evaluated once, 5 seeds × 2 restarts. The baseline is the
**majority-class rate of the exact test split — 0.6923, not 0.5**.

| arm | held-out | train | seeds above baseline |
|---|---|---|---|
| ALS alone (reserved channel = zeros) | 0.6308 ± 0.1099 | 0.8169 | 1/5 |
| **hybrid (the Icarus's real response)** | **0.9846 ± 0.0427** | 0.9972 | **5/5** |
| hybrid, response shuffled across samples | 0.6231 ± 0.1449 | 0.7859 | 1/5 |
| hybrid, scale-matched random channel | 0.6462 ± 0.0623 | 0.7859 | 0/5 |

| paired comparison | difference | W/L/T | verdict |
|---|---|---|---|
| **hybrid − ALS alone** | **+0.3538 ± 0.0919** | **5/0/0** | **SIGNIFICANT** |
| **hybrid − shuffled response** | **+0.3615 ± 0.1150** | **5/0/0** | **SIGNIFICANT** |
| **hybrid − random channel** | **+0.3385 ± 0.0785** | **5/0/0** | **SIGNIFICANT** |
| ALS alone − shuffled response | +0.0077 ± 0.0708 | 2/1/2 | not significant |
| shuffled − random | −0.0231 ± 0.1569 | 1/2/2 | not significant |

**This is the right pattern, and it is the pattern the controls exist to
produce.** The hybrid beats the ALS alone. It also beats a channel filled
with *another sample's* real Icarus response, and a channel filled with
noise. The three controls are statistically indistinguishable from one
another — so the extra input width buys nothing, and the gain comes from
the Icarus's *specific* response.

A detail worth recording: on seed 44 the ALS-alone arm reaches **1.0000
train accuracy and 0.5385 test accuracy** — it memorised the training set
while failing the test. That is what a model does when the task is
unidentifiable from its representation, and it is the expected signature of
this design rather than a malfunction.

### 22.4 What E0 does NOT show

- **Not equal information access.** The Icarus was given the true sugar
  and bitter populations; the ALS was given only a noisy bitter flag. The
  result shows that **complementary representations combine into a
  capability neither has alone**. It does **not** show that the Icarus's
  architecture is better than the ALS's.
- **The ALS's graph processing contributed nothing.** Its features are
  noise plus one flag, by construction. E0 says nothing about the GNN.
- **The ALS → Icarus direction was not exercised.** The channel was
  one-way. The drive path exists and is implemented (`PopulationRateQuantiser`
  → three population rates) but was not part of this experiment.
- **The memory-horizon mechanism is still untested on real substrates.**
  That needs REQ-ICA-1: the reconnaissance measured that the real
  Icarus's state does not survive a bin boundary, so its horizon exists
  *within* a trial but cannot be *addressed* mid-trial.
- **n = 5 seeds**, one task, three world states, and a 2-way label.
- **The reserved channel is an interim mechanism.** It works because the
  ALS consumes `node_features` through its ordinary input path; the
  adapter's own documented port (`graph.metadata['icarus_activity']`) is
  still inert against the real ALS until REQ-ALS-1 lands.

### 22.5 FROZEN MILESTONE

E0 is a **frozen experimental milestone**. Its task, its arms, its
protocol, its results and its success criteria are fixed; later
experiments must not modify them or re-interpret them. The result files
are checksummed in `prototypes/results/e0_FROZEN.json` and the commit is
tagged `e0-frozen`. Any later work that touches E0's artefacts must state
explicitly that it is doing so and why.

### 22.6 Cost

The real substrate is not cheap: **7.3 s per 200 ms trial** on 40,290
neurons (876 s to precompute 120 trials). The responses are cached, so the
training loop does not pay it repeatedly. A fully coupled variant — the
Icarus re-run every epoch — costs `samples × epochs × 7.3 s`, which is why
E0 is the cached design and why a longer trial would be the first thing to
optimise.

---

## 23. STAGE 17 / E1 — THE SAME EXPERIMENT THROUGH THE DOCUMENTED ROUTES

E0 used two **interim** routes, because the documented ones did not exist
when it was written. E1 runs the *same* experiment through the
**documented** routes and asks whether the conclusion holds.

| | E0 (interim) | E1 (documented) |
|---|---|---|
| Icarus → ALS | the response in a reserved node-feature column | the ALS's `GraphData.activity_features` port (**REQ-ALS-1**) |
| ALS → Icarus | one whole trial per ALS step | the Icarus driven in **50 ms bins with the state carried** (**REQ-ICA-1**) |

Both are exercised as the *documenting* teams define them: the worker uses
the ALS's own `GraphData` and the ALS's own `build_model` with
`gnn.activity_dim`, and the Icarus's own `lif_stateful.step_lif`. Not
through the prototype's adapter — that would test the adapter rather than
the port.

**A SANDBOX, NOT A MODIFICATION.** The script copies the ALS's `src/` and
the Icarus's `fly/` into the scratch directory, applies the two proven
reference implementations there, and runs everything as a subprocess.
Neither external repository was written to.

### 23.1 The Icarus route is the same substrate

All 120 responses were recomputed through the bin-wise route — 2000 steps
of 0.1 ms in 4 bins of 500 steps, the state carried across every
boundary — and compared against E0's cached whole-trial responses.

**Every response is bit-identical** (max absolute difference **0.000e+00**).

This is a stronger claim than the earlier 600-neuron probe, because it is
now measured on the **real 40,290-neuron substrate** over the **whole
120-sample task**, and it re-confirms that the state carried across a bin
boundary (membrane, conductance, refractory history, the pending-kick
ring buffer, and the RNG state) is exactly what the whole-trial route
keeps internal.

A separate direct diagnostic on the full substrate — the original
`simulate_lif` against `step_lif`, one 200 ms trial — gave 9641 spikes
both ways, `v_final` maximum absolute difference **0.0**, and **zero**
neurons differing in spike count.

### 23.2 The result through the documented routes

Held-out protocol, stratified split, checkpoint on validation, test once,
5 seeds × 2 restarts. The baseline is the majority-class rate of the
exact test split: **0.6923**, not 0.5.

| arm | E0 (interim) | **E1 (documented)** | above baseline |
|---|---|---|---|
| ALS alone | 0.6308 ± 0.1099 | 0.6077 ± 0.0919 | 0/5 |
| **hybrid** | 0.9846 ± 0.0427 | **1.0000 ± 0.0000** | **5/5** |
| response shuffled | 0.6231 ± 0.1449 | 0.6154 ± 0.1218 | 0/5 |
| random channel | 0.6462 ± 0.0623 | 0.6462 ± 0.0785 | 0/5 |

| paired comparison | E0 | **E1** | same sign | same significance |
|---|---|---|---|---|
| hybrid − ALS alone | +0.3538 ± 0.0919 | **+0.3923 ± 0.0919** | yes | yes |
| hybrid − shuffled | +0.3615 ± 0.1150 | **+0.3846 ± 0.1218** | yes | yes |
| hybrid − random | +0.3385 ± 0.0785 | **+0.3538 ± 0.0785** | yes | yes |
| ALS alone − shuffled | +0.0077 ± 0.0708 | −0.0077 ± 0.1409 | — | both n.s. |

**The conclusion holds.** Every headline comparison keeps its sign and its
significance, and the controls remain statistically indistinguishable from
one another. Through the documented routes the hybrid reaches **1.0000**
on every seed — a perfect score on the held-out split.

**E1 does not change E0's conclusion; it changes the mechanism by which
the conclusion is reached.** E0's numbers remain the frozen milestone.

### 23.3 What E1 does not establish

- **The reference implementations are not adopted.** They are proven and
  handed over; the ALS and Icarus development agents own the decision to
  adopt them. Until then, the production adapter still uses the interim
  routes.
- **The Icarus route being equivalent is not the same as the memory
  horizon being usable.** Equivalence says the bin-wise route is the same
  substrate. Whether the substrate's horizon can be *addressed* at the
  partner's clock rate — and whether the long-horizon mechanism transfers
  — is **E2**, and it is still untested.
- **n = 5 seeds, one task.** E1 is an interoperability check, not a new
  scientific result.

---

## 24. STAGE 18 / E2 — A NULL, AND WHAT IT ESTABLISHES

**Result: the hybrid's retained substrate state did NOT improve performance.**
`hybrid_stateful` did not beat `hybrid_stateless` (the reviewer's mandatory
control). This is reported as the null it is, with the diagnosis the
programme's standard requires.

### 24.1 The task

"Delayed match": an object **v1** appears (the substrate is stimulated with
its population); 12 blank ALS steps (600 ms); then **v2** appears (the
substrate is stimulated again). **Label: `v1 == v2`.** Five arms,
including the mandatory stateless control, on the real ALS through the
documented `activity_features` port, with **sequence-level** splits and
per-class reporting.

### 24.2 The numbers

| arm | held-out | above baseline |
|---|---|---|
| **ALS alone** | **0.7429 ± 0.1345** | **5/5** |
| hybrid stateful | 0.6429 ± 0.1774 | 4/5 |
| hybrid stateless | 0.6857 ± 0.1345 | 5/5 |
| hybrid, history shuffled | 0.5143 ± 0.1706 | 2/5 |
| hybrid, random channel | 0.5429 ± 0.1011 | 3/5 |

| paired comparison | mean | CI | verdict |
|---|---|---|---|
| **stateful − stateless** | **−0.0429 ± 0.0793** | 0W/2L/3T | **not significant** |
| stateful − ALS alone | −0.1000 ± 0.2313 | 0W/2L/3T | not significant |
| stateful − shuffled | +0.1286 ± 0.1818 | 3W/0L/2T | not significant |
| stateful − random | +0.1000 ± 0.1611 | 3W/1L/1T | not significant |

### 24.3 WHY: three measured facts, not speculation

**(a) The task is solvable by the ALS alone.** `als_only` reached 0.7429,
above baseline on 5/5 seeds. The ALS's *raw* logit-level memory of the
step-1 value at a 12-step gap measured ~0.013, and the design took that
to mean "effectively gone". **That inference was wrong**: a *trained*
readout exploits a small but consistent signal. The gate as designed — a
probe on raw features — did not catch this, because the thing that
matters is whether a TRAINED ALS can recover the label from its own
features, and it can.

**(b) The substrate's transient signature is gone by the read step.**
Measured on the task's own sequences: after the 600 ms gap plus the
unstimulated read step, the **sugar** residual is **0.0** in both
populations. The stateful and stateless responses to a sugar-history
sequence are therefore essentially identical (771.7 vs 776.5 spikes). The
600 ms gap outlived the sugar transient, exactly as the 4000 ms stability
measurement predicted it would at ~750 ms.

**(c) The persistent signature survives but is SWAMPED by the drive.** The
**bitter** residual survives the gap (36.7 spikes). But when v2 is also
bitter, the drive produces ~870 spikes and the retained 36 is
indistinguishable (870.0 stateful vs 866.9 stateless). The retained state
is visible ONLY when v2 is the *other* population — 9 of 60 sequences
(15%).

**Net: the retained signal is usable in 15% of sequences, and the ALS's
own memory already covers the other 85%.**

### 24.4 The per-class breakdown — the review's warning, confirmed

| history | stateful − stateless | verdict |
|---|---|---|
| sugar (transient) | −0.0545 ± 0.1010 | not significant |
| bitter (self-sustaining) | +0.0000 ± 0.2927 | not significant |

The review warned that the self-sustaining bitter population could
dominate the aggregate and conceal a failure of the transient sugar
pathway. It did not dominate — **both pathways contribute nothing**. For
bitter histories the retained signal is swamped by the drive; for sugar
histories it no longer exists.

### 24.5 What this establishes

1. **The substrate's retained state is NOT a general-purpose memory.** It
   is (a) a transient that dies within ~750 ms and (b) a self-sustaining
   state in one population that persists but is not a *timing* memory —
   it does not encode how long ago the stimulus occurred.
2. **There is no window, for this encoding, in which the substrate
   remembers and the ALS does not.** Where the substrate's transient
   pathway still works, the ALS's own memory also works. Where the ALS
   has forgotten, the substrate's transient pathway has failed too.
3. **The ALS's own memory is a real competitor**, not a nuisance
   variable. Any future claim that the substrate contributes temporal
   information must be measured against a trained ALS with access to the
   same history, not against a raw logit-influence number.

### 24.6 The interpretation, stated precisely

Per the review's requirement: **12 steps establishes substantial
attenuation of the ALS's memory, not complete forgetting** — and in this
experiment the attenuation was not enough. The claim this experiment
*can* support is narrow: at a 600 ms delay with this encoding, the
substrate's retained state added nothing that the ALS's own attenuated
memory did not already provide. It does **not** support "the Icarus
remembers something the ALS has entirely forgotten", and it does **not**
refute the architecture — it bounds where the architecture's advantage
can appear.

### 24.7 What a positive result would require

Three changes, each measured rather than assumed:

- **A gap beyond the ALS's usable memory** — which the ALS's own learning
  sets, not the raw logit number. The ALS solved the task at 600 ms; the
  gap would have to be longer, and the ALS's limit measured directly.
- **An encoding whose transient pathway survives that gap.** The sugar
  signature does not. Either a different population pair, or reading the
  retained state at an UNSTIMULATED step (the design's E2-A variant),
  where the persistent signature is not swamped by the drive.
- **A task where the retained state is not redundant with the ALS's own.**
  The cleanest version: the ALS never sees the history at all (the
  design's "hidden history" variant), so the substrate is the only route.

### 24.8 Bookkeeping

60 sequences, 5 seeds × 2 restarts, sequence-level splits, per-class
reporting on every arm, the identifiability gate measured three ways
(v2 alone 0.5000 = baseline; the stateless channel 0.6429; the stateful
channel 0.5000). Artefacts: `prototypes/results/e2_task.json`,
`e2_<arm>.json` × 5, `e2_merged.json`. E0's frozen artefacts are
unchanged; both external repositories untouched.
---

## 25. STAGE 18b / E2-A — THE POSITIVE RESULT, AND WHY IT WAS HIDDEN

E2-B's null was not the architecture failing; it was the **read step**
masking the retained state behind a concurrent drive, and the ALS's own
memory making the substrate redundant. E2-A removes both, using the
**same substrate run** — no new substrate compute.

**Two changes, each made for a measured reason:**

1. **The substrate is read at an UNSTIMULATED step.** The channel is the
   residual after the gap, not the response to the v2 drive — so the
   retained state is not swamped by a concurrent stimulus (E2-B: 36
   retained spikes invisible next to ~870 driven ones).
2. **The history is HIDDEN from the ALS.** Its features carry only v2 at
   the read step. The substrate is the **only** route to v1, so the ALS's
   own memory cannot make the substrate redundant (E2-B: `als_only`
   reached 0.7429 on its own attenuated memory).

### 25.1 The result

| arm | held-out | above baseline |
|---|---|---|
| ALS alone | 0.6714 ± 0.1611 | 4/5 |
| **hybrid stateful** | **1.0000 ± 0.0000** | **5/5** |
| hybrid stateless | 0.6714 ± 0.1611 | 4/5 |
| hybrid, history shuffled | 0.5714 ± 0.1881 | 3/5 |
| hybrid, random channel | 0.5143 ± 0.0397 | 1/5 |

| paired comparison | mean | CI | verdict |
|---|---|---|---|
| **stateful − stateless** | **+0.3286 ± 0.1611** | **5W/0L/0T** | **SIGNIFICANT** |
| stateful − ALS alone | +0.3286 ± 0.1611 | 5W/0L/0T | SIGNIFICANT |
| stateful − shuffled | +0.4286 ± 0.1881 | 5W/0L/0T | SIGNIFICANT |
| stateful − random | +0.4857 ± 0.0397 | 5W/0L/0T | SIGNIFICANT |

**The stateful arm beats every control, 5W/0L/0T on all four, and reaches
a perfect 1.0000 on every seed.**

### 25.2 The identifiability gate, three ways

| probe | accuracy |
|---|---|
| the label from v2 alone (the ALS's own features) | 0.5000 = baseline |
| the label from the stateless channel (a reset substrate) | 0.5000 = baseline |
| the label from the retained residual alone | 0.5000 = baseline |

**None of the three determines the label alone.** The residual carries
the *history* (bitter → 36.7 residual spikes, sugar → 0.0), v2 is in the
ALS's features, and the **label is their conjunction** — which is exactly
what the trained hybrid computes. The gate therefore rules out every
single-channel explanation, including the substrate's.

### 25.3 The per-class breakdown — the review's warning, vindicated twice

| | stateful | stateless |
|---|---|---|
| history = sugar (n=10/seed) | **1.0000** | 0.9091 |
| history = bitter (n=4/seed) | **1.0000** | **0.0667** |
| label = same | 1.0000 | 0.7429 |
| label = different | 1.0000 | 0.6000 |

The two zero-channel arms (`als_only` and `hybrid_stateless` — in this
variant they receive literally identical inputs, so their identical
scores are expected) **collapsed to a degenerate constant predictor**:
they always guess "the history was sugar", which scores 0.91 on
sugar-history sequences and 0.07 on bitter-history ones. Their aggregate
0.6714 looks like it is "above baseline"; the per-class split shows it is
a majority-class guess on the history, learned from a chance imbalance in
the training split.

**This is the review's warning working exactly as intended** — the
aggregate concealed a degenerate predictor, and the per-class split
exposed it.

And the stateful − stateless advantage by history:
sugar **+0.0909** (n.s. — the stateless arm was already guessing right on
sugar), bitter **+0.9333 ± 0.1851, SIGNIFICANT** — the retained state is
what makes the *bitter* history decodable. The sugar history is decodable
through the *absence* of a residual, which is a weaker and asymmetric
code, and the report says so rather than claiming a symmetric memory.

### 25.4 What E2 now establishes

> **Persistent internal substrate state can preserve task-relevant
> information across a delay, and deliver it to the learning system in a
> form it can use — where neither the learning system's own memory nor a
> reset substrate can.**

This is the reviewer's expected conclusion, now met with the mandatory
controls, a three-way identifiability gate, sequence-level splits, and a
per-class breakdown.

**The honest qualifications:**

- The substrate's contribution is **asymmetric**: the bitter history is
  decoded from a *present* residual; the sugar history from an *absent*
  one. The substrate is not a symmetric, general-purpose memory — §24.5's
  finding stands.
- The delay is 600 ms, bounded by the sugar transient (measured), not
  chosen freely.
- n = 60 sequences, 14 per test split, 5 seeds. The stateless arm's
  0.6714 is a degenerate predictor, not a competitor.
- The claim is about **this** task and **this** encoding. It does not
  establish a general temporal-memory capability.

### 25.5 Why E2-B's null and E2-A's positive are both required

E2-B alone would have read as "the architecture does not help". E2-A
alone would have read as "the architecture helps". Together they
localise the mechanism precisely:

- the retained state **is** usable when it is not masked by a concurrent
  drive (E2-A);
- it is **not** usable when the read is made through a stimulus on the
  same population (E2-B);
- and it is **redundant** when the learning system has its own access to
  the history (E2-B's `als_only` arm).

That three-way localisation is a much stronger result than either experiment
alone, and it is the direct product of running the review's mandatory
control rather than stopping at a demonstration.
---

## 26. STAGE 18c / E2-R — ROBUSTNESS AND TRANSFER

The review's brief: *is E2-A a reproducible computational capability, or
a successful solution to one narrowly configured task?* Five robustness
tests, the architecture **frozen** throughout — no new memory mechanism,
no change to the neural populations, no change to the integration logic.
Only the experimental conditions vary.

### 26.1 The reference condition reproduces on independently generated data

Run A: **100 NEW sequences** from a new generation seed (nothing shared
with E2's 60), **40 in the test split** against E2's 14.

| arm | held-out | above baseline |
|---|---|---|
| ALS alone | 0.5909 ± 0.0000 | 0/5 |
| **hybrid stateful** | **1.0000 ± 0.0000** | **5/5** |
| hybrid stateless | 0.5909 ± 0.0000 | 0/5 |
| hybrid, history shuffled | 0.6182 ± 0.0505 | 2/5 |

The result reproduces at 1.0000 on every seed, and **every control now
sits exactly at the majority-class baseline**. E2-A's 5-seed run had the
two zero-channel arms at 0.6714 — a degenerate "the history was sugar"
predictor that the aggregate had hidden. With 40 test sequences instead
of 14 that artifact is gone. The larger held-out set did not merely
confirm the result; it **removed a confound from the original**.

### 26.2 The review's statistical warning was correct, and it bit

At 5 seeds, the review's standard was not met:

| test | p |
|---|---|
| Wilcoxon signed-rank (exact) | 0.02535 |
| sign test (weaker assumption) | **0.06250** |
| Holm-corrected over the family of 4 | **0.07604 → not rejected** |

**With 5 paired seeds the two-sided sign test cannot reach 0.05 — the
minimum attainable value is 2/32 = 0.0625.** A 5/5 win record is not
sufficient to establish significance under every test. Exactly as the
review said.

**Fixed by raising the seed count to 12**, which the power calculation
requires (≥8 for a Holm-corrected family of 4):

| arm | held-out | above baseline |
|---|---|---|
| **hybrid stateful** | **1.0000 ± 0.0000** | **12/12** |
| hybrid stateless | 0.5909 ± 0.0000 | 0/12 |

| test | p |
|---|---|
| Wilcoxon signed-rank (exact) | **0.0004883** |
| sign test (weaker assumption) | **0.0004883** — the two agree |
| Holm-corrected over the family of 4 | **0.0019533 → REJECTED** |

The exact test, the weaker-assumption cross-check and the family-wise
correction all agree.

*A reporting correction:* the symmetry check had been reporting a failed
assumption when all 12 differences are identical. The distribution is a
point mass — symmetric by construction — and the skewness is undefined
(0/0), so the check is **degenerate, not failed**. It now says so.

### 26.3 Zero-shot transfer — the most consequential test

The review's warning: *"Frozen model weights alone do not guarantee that
the entire evaluation pipeline is transfer-free."* Correct, and acted on:
the channel's **normalisation statistics are frozen from the source too**,
so no calibration, threshold adjustment or target-fitted preprocessing
can influence any target evaluation. The artefact records this.

Source: trained at 600 ms, 1000 Hz, no distractor → 1.0000.

| zero-shot target | held-out | sugar class | bitter class |
|---|---|---|---|
| A @ **100 ms** | **1.0000 ± 0.0000** | 1.000 | 1.000 |
| A @ **300 ms** | **0.9909 ± 0.0252** | 1.000 | 0.980 |
| B @ 600 ms, **250 Hz** | **1.0000 ± 0.0000** | 1.000 | 1.000 |
| C @ 600 ms, **with a distractor** | **0.4000 ± 0.0694** | **0.040** | 1.000 |

**The learned conjunction transfers across delay (100, 300, 600 ms) and
across a 4× change in stimulus intensity, with zero retraining.** ALS
learned something reusable about the substrate's representation — not a
memorised mapping.

### 26.4 The distractor failure is a substrate result, not a hybrid failure

The review asked to distinguish two things: *the original memory signal
surviving the distractor*, versus *the hybrid learning to compensate for
a predictable distractor*. Those are different findings, and the
substrate measurement settles it.

**The residual at the read step, by history (substrate level, no hybrid
involved):**

| run | history | sugar residual | bitter residual |
|---|---|---|---|
| A (1000 Hz) | sugar | 0.00 ± 0.00 | **0.00 ± 0.00** |
| A (1000 Hz) | bitter | 0.00 ± 0.00 | **37.09 ± 2.33** |
| B (250 Hz) | sugar | 0.00 ± 0.00 | **0.00 ± 0.00** |
| B (250 Hz) | bitter | 0.00 ± 0.00 | **37.45 ± 2.29** |
| C (+bitter distractor) | sugar | 0.00 ± 0.00 | **37.88 ± 1.74** |
| C (+bitter distractor) | bitter | 0.00 ± 0.00 | **37.22 ± 2.30** |

Best-threshold separability of the history from the residual: **A 1.000,
B 1.000, C 0.600.**

1. **Intensity: the residual representation is completely insensitive to a
   4× reduction in input magnitude** (B: 37.45 ± 2.29 vs A's
   37.09 ± 2.33 — statistically indistinguishable). The substrate's
   response saturates. This answers the review's test 4 at the source,
   not just at the hybrid.
2. **The distractor destroyed the information at the substrate.** With the
   bitter population driven during the gap, its residual is present
   *regardless of history* (37.88 for sugar histories, 37.22 for bitter
   histories — fully overlapping). The "absence of bitter residual" code
   that carries the sugar history is **gone**, because the distractor
   itself makes the carrier active.

So the zero-shot 0.400 is **not** the hybrid failing to compensate: there
is nothing left to compensate *with*. The history is no longer present
in the channel. The model is not broken — it is faithfully reading a
residual that has been overwritten, and the per-class split shows
precisely that: sugar histories 0.040 (systematically misread as bitter),
bitter histories 1.000 (correct, because the distractor's bitter activity
happens to agree with a bitter history).

**This is the architecture's operating boundary, located at the
substrate rather than in the learning system.**

### 26.5 The delay curve

The residual is read at three delays along one gap, because reading does
not disturb the substrate. The curve and the delay-transfer test come
from a single run.

| delay | stateful | stateless |
|---|---|---|
| 100 ms | 1.0000 | 0.5909 |
| 300 ms | 0.9909 | 0.5909 |
| 600 ms | 1.0000 | 0.5909 |

**Performance is stable across the tested interval** — the representation
is not dependent on a narrow timing window. And a model trained at
600 ms transfers to 100 ms and 300 ms with zero retraining, so the
operating range is a property of the *representation*, not of a
particular training point.

### 26.6 What E2-R establishes

> The E2-A mechanism is **not** a narrow benchmark result. It reproduces
> at 1.0000 on 100 independently generated sequences with a 40-sequence
> held-out set; it survives a Holm-corrected exact test with 12 seeds; it
> transfers **zero-shot** across delay (100–600 ms) and across a 4×
> change in stimulus intensity; and it has a precisely located failure
> mode — interference that drives the memory carrier itself destroys the
> information **in the substrate**, before the learning system ever sees
> it.

**The qualifications the review asked for, carried forward:**

- The architecture was **frozen** throughout. Nothing was changed to
  rescue a condition.
- The delay range tested is 100–600 ms, bounded by the measured
  sugar-survival window, not arbitrarily extended.
- The distractor used was the **memory carrier itself** — the most
  adversarial interference available, because the substrate provides only
  two named populations (`sugar_R`, `bitter_R`). Run D adds the
  complementary case, the *other* population as distractor, which
  separates "interference per se" from "interference by the carrier".
- **Task-relevant retained state, not general-purpose memory.** §24.5's
  asymmetry stands: bitter is carried by a *present* residual, sugar by
  an *absent* one — and run C shows exactly how fragile an absence-based
  code is.
---

## 27. STAGE 18d — THE DISTRACTOR LIMITATION IS NOT RECOVERABLE BY LEARNING

§26.4 located the interference failure **in the substrate**: with the bitter
population driven during the gap, its residual is present regardless of history
(37.88 for sugar histories, 37.22 for bitter), so the history's separability from
the channel collapsed from 1.000 to **0.600**. That predicts a specific outcome:
if the information is gone before the receiver sees it, **no amount of training on
that condition can recover it** — the hybrid cannot learn to compensate for a
signal that no longer carries the history.

**Run C retrained, 40 sequences, 5 seeds, 2 restarts, 40 epochs:**

| arm | held-out | majority baseline | above baseline |
|---|---|---|---|
| ALS alone | 0.5750 ± 0.0500 | 0.6250 | 0/5 |
| **hybrid stateful** | **0.5750 ± 0.0306** | 0.6250 | **0/5** |
| hybrid stateless | 0.5750 ± 0.0500 | 0.6250 | 0/5 |
| hybrid, history shuffled | 0.5750 ± 0.0500 | 0.6250 | 0/5 |
| hybrid, random channel | 0.6250 ± 0.0000 | 0.6250 | 0/5 |

| paired | per-seed differences | mean |
|---|---|---|
| stateful − stateless | [0.0, 0.0, 0.0, −0.125, +0.125] | **+0.0000** |

**The prediction holds.** The stateful arm does not beat the majority baseline on
any seed, and the paired difference against the stateless arm is exactly zero on
average with one win, one loss and three exact ties. **No arm solves the distractor
condition — not the hybrid, not the controls, and not with retraining.**

This is the review's distinction settled cleanly:

| question | answer | evidence |
|---|---|---|
| Does the memory signal survive the distractor? | **No.** | substrate separability 1.000 → 0.600 |
| Can the hybrid learn to compensate for a predictable distractor? | **No.** | retrained stateful arm 0/5 above baseline |

**The limitation is a property of the substrate's information-retention mechanism,
not of the learning system.** Fixing it would require changing how the substrate
retains information (or using a non-carrier population for the interfering
activity), not changing what ALS learns. That is exactly the distinction §26.4
drew, now confirmed by a second measurement rather than by inference.

**Honest scope:** n = 40 sequences, 8 in the test split, 5 seeds. The null is
reported as a null: the paired mean difference is +0.0000 with a spread of
±0.0884, so this is a *measured absence of an effect under this condition*, not a
proof that no effect could ever exist. And the distractor used was the memory
carrier itself — run D (the other population as distractor) tests the milder case
and is in progress.


---

## 28. STAGE 18e — E2-R CONSOLIDATED: THE DELAY CURVE AND THE INTENSITY CURVE

### 28.1 Performance versus delay (retrained, same substrate run)

The residual reads at 100/300/600 ms do not disturb the substrate, so all
three delays come from ONE run of 100 independently generated sequences.

| delay | hybrid stateful | majority | above baseline | hybrid stateless |
|---|---|---|---|---|
| **100 ms** | **1.0000 +/- 0.0000** | 0.5909 | **5/5** | 0.5909 (0/5) |
| **300 ms** | **1.0000 +/- 0.0000** | 0.5909 | **5/5** | 0.5909 (0/5) |
| **600 ms** | **1.0000 +/- 0.0000** | 0.5909 | 5/5 (12/12 at 12 seeds) | 0.5909 (0/12) |

**Performance is STABLE across the tested interval.** In the review's terms:
not a gradual decline, not bitter-reliable-sugar-deteriorates, not a narrow
timing window. The first quantitative estimate of the useful temporal
operating range of this integration mechanism is therefore **at least 600 ms**
- and it is a *lower* bound, because 600 ms was the longest delay read from
the run; nothing beyond it was tested.

The zero-shot transfer curve agrees with the retrained one: weights frozen at
600 ms transfer to 100 ms (1.0000) and 300 ms (0.9909 +/- 0.0252) with no
target-fitted preprocessing.

### 28.2 Run B: stimulus intensity (250 Hz, one quarter of the reference)

| arm | held-out | majority | above baseline |
|---|---|---|---|
| ALS alone | 0.5400 +/- 0.0600 | 0.6000 | 0/5 |
| **hybrid stateful** | **1.0000 +/- 0.0000** | 0.6000 | **5/5** |
| hybrid stateless | 0.5400 +/- 0.0600 | 0.6000 | 0/5 |
| hybrid, history shuffled | 0.4800 +/- 0.1068 | 0.6000 | 1/5 |
| hybrid, random channel | 0.5600 +/- 0.0245 | 0.6000 | 0/5 |

**The hybrid solves the task at a quarter of the reference intensity when
trained there, and at full intensity with frozen weights** (zero-shot, 1.0000).
The substrate explains why: its residual is *insensitive* to a 4x reduction in
input magnitude (37.45 +/- 2.29 at 250 Hz vs 37.09 +/- 2.33 at 1000 Hz), so the
representation saturates and the identity of the stimulus survives the change
in scale. Intensity is not the substrate's fragile dimension; the carrier
population's activity during the gap is (section 27).

### 28.3 The E2-R picture in one table

| dimension | reference | result |
|---|---|---|
| new sequences, new generation seed | 100 (test 40) | reproduced, 1.0000 |
| statistical strength | 12 seeds | Wilcoxon p=0.0004883, sign p=0.0004883, Holm p=0.00195 |
| delay 100-600 ms | retrained + zero-shot | **stable** |
| intensity 4x weaker | retrained + zero-shot | **1.0000 both ways** |
| interference (carrier population) | retrained | **fails, and is not recoverable by learning** (0/5 above baseline) |
| where the failure lives | substrate | separability 1.000 -> 0.600 |


---

## 29. STAGE 18f — RUN D: THE INTERFERENCE MECHANISM IS POPULATION-SPECIFIC

Run C drove the **bitter** population during the gap - the population that
carries the memory code - and the code was destroyed. Run D drives the
**sugar** population instead: the same amount of neural activity during the
same interval, in the other population. 40 sequences, seed 780, 1000 Hz,
same architecture, same read point.

### 29.1 Substrate measurement (no hybrid involved), 600 ms

| condition | distractor | v1=sugar: bitter residual | v1=bitter: bitter residual | **separability** |
|---|---|---|---|---|
| A reference | none | 0.00 (n=56) | 37.09 (n=44) | **1.000** |
| B | none, 250 Hz | 0.00 (n=20) | 37.45 (n=20) | **1.000** |
| **C** | **bitter (the carrier)** | **37.88 (n=17)** | **37.22 (n=23)** | **0.600** |
| **D** | **sugar (not the carrier)** | **0.00 (n=25)** | **36.80 (n=15)** | **1.000** |

Run D is preserved at **every** read point - 100 ms (1.000), 300 ms (1.000) and
600 ms (1.000) - with 25 of 40 sequences showing exactly zero residual, the
same signature as the reference condition.

**The interference is population-specific.** The representation is not
"vulnerable to distractors" in general: it is robust to a substantial amount
of concurrent neural activity during the retention interval, and it fails only
when that activity occurs **in the population that carries the code**.

This is the distinction the review asked for. A system that merely failed
under interference would have told us the architecture is fragile. What we
have instead is a specific mechanism with a specific boundary:

> The substrate encodes the sugar history by the **absence** of bitter
> population activity. Any activity in that population during the gap is
> therefore indistinguishable from a bitter history. Activity anywhere else
> is invisible to the code.

### 29.2 What this means for the architecture

The failure mode is not noise, not capacity, and not the learning system. It
is an **aliasing** in the encoding: the code uses one population's silence as
a bit, and therefore cannot distinguish "silent because sugar" from "active
because a distractor". The architectural remedy is therefore not a better
learner but a **code that does not alias** - for example a second carrier with
its own silence bit, or an error-correcting code across populations. That is a
substrate-design question, and it is now precisely stated.

It also sharpens the asymmetry already documented in section 24.5: the bitter
history is carried by a *positive* residual and the sugar history by an
*absence*. A positive code and a negative code are not equally robust, and
this experiment measures the asymmetry directly.


### 29.3 Behavioural confirmation: the hybrid still solves it under D

The substrate measurement predicts that run D should be solved like the
reference. It is. 40 sequences, seed 780, 5 seeds, 2 restarts, 40 epochs:

| arm | held-out | majority | above baseline |
|---|---|---|---|
| ALS alone | 0.5200 +/- 0.0200 | 0.5000 | 1/5 |
| **hybrid stateful** | **0.9800 +/- 0.0200** | 0.5000 | **5/5** |
| hybrid stateless | 0.5200 +/- 0.0200 | 0.5000 | 1/5 |
| hybrid, history shuffled | 0.5600 +/- 0.0600 | 0.5000 | 2/5 |

Per class, the stateful arm reads sugar 1.000 (n=6) and bitter 0.750-1.000
(n=4). The hybrid's answer under D is essentially the reference answer
(1.0000 -> 0.9800), which is what the substrate's separability predicted.

### 29.4 The complete interference picture

| condition | distractor | substrate separability | hybrid held-out |
|---|---|---|---|
| A reference | none | 1.000 | 1.0000 (12/12 seeds) |
| B | none, 250 Hz (4x weaker) | 1.000 | 1.0000 (5/5) |
| C | **bitter - the memory carrier** | **0.600** | **0.5750 (0/5)** - and not recoverable by retraining |
| **D** | **sugar - not the carrier** | **1.000** | **0.9800 (5/5)** |

The representation tolerates a fourfold reduction in stimulus magnitude, every
delay from 100 to 600 ms, and substantial concurrent neural activity during the
retention interval. It fails in exactly one place: when the activity occurs in
the population that carries the code, where the encoding aliases "silent
because sugar" into "active because a distractor".

That is a **population-specific interference mechanism**, located in the
substrate's encoding and not in the learning system, and it is the condition
under which the integration genuinely breaks. Every other interference we
tested - scale, timing, and activity in the other population - leaves the
result intact.


---

## 30. CADENCE G1 — THE UPSTREAM'S PUBLISHED BENCHMARK REPRODUCES EXACTLY

After three invalid attempts (section 31), the `recall` suite was reproduced
**exactly**, with no deviations and no change to the 900-second cap.

### 30.1 The reproduction setup

| | |
|---|---|
| **code** | `3aa93ad39ddd1cdba546d6fbadc21eedbb905b37` — the commit that produced the receipt (**57/57** of the receipt's source-manifest digests match) |
| **protocol** | `protocol-finite-2.json`, sha256 `a91ddb67...` — byte-identical to the receipt's `protocol_sha256` |
| **receipt** | `finite-2-2026-10-08.json.gz` (selected explicitly; the maintainer's audit copy has a *patched* runner and is not interchangeable) |
| **threads** | MKL/NUMEXPR/OMP/OPENBLAS all = 1 — the upstream's own declared configuration |
| **deviations** | **none** |

### 30.2 The three verdicts

| verdict | result | evidence |
|---|---|---|
| **local reproducibility** | **PASS** | two independent runs identical metric-wise **and** gate-wise |
| **protocol conformance** | **PASS** | protocol digest matches, founder seeds match (304/305/306), metric-path sets match, no reasons |
| **historical reproduction** | **PASS (exact)** | **624 / 624 metric paths exactly equal, worst deviation 0.0**, gate vectors identical |

The strict `G1` field reads **PASS (exact)**. Zero founders capped.

### 30.3 The numbers

| | upstream (macOS arm64) | ours (Windows x86-64) |
|---|---|---|
| founder 304 | 60.4 s | 136.5 / 139.7 s (two runs) |
| founder 305 | 73.1 s | 136.3 / 155.2 s |
| founder 306 | 51.0 s | 143.1 / 131.8 s |
| total | 184.7 s | 419 s / 429 s |

Our hardware is ~2x slower — a normal cross-platform gap — and the results are
**bit-identical** despite it.

### 30.4 What this does and does not establish

The upstream's published `recall` result is now **independently verified**:
by digest, from the released history, on different hardware, with the
receipt's own code state. That is the strongest form of reproduction
available, and it also means the upstream's benchmark is usable as an
independent reference for Cadence.

**It reproduces the upstream's failures too, which is what G1 means.** The
published gates for this suite are mostly *false*: the receipt's own intact
accuracies are 0.458-0.500 against a gate of `intact >= 0.8`, and our rerun
reproduces that gate vector exactly: of the 39 condition-founder pairs, the
same **3** pass in both the published receipt and our rerun, and every metric
path is equal. The upstream's README says the
instrument "tests one declared neural-graph/trace recipe; it does not
establish general recall". So:

- **G1 (reproduction): PASS.** The implementation reproduces its documented
  behaviour.
- **G2 (competence) is a separate question, and for this suite the answer is
  already visible in the published result: Cadence does not clear the recall
  suite's own gates at these horizons.** That is a statement about Cadence's
  capability, established against its own upstream protocol, and it is
  recorded as such rather than smoothed over by the reproduction.

### 30.5 What this says about the programme

The two failed attempts were not wasted: they produced the rules that made
this one valid (the capped-run rule, the three-verdict structure, the
receipt-selection trap, the environment record) and they located the
producing commit by digest. The net result is that Cadence's published
benchmark is now an independently verified reference rather than an
unverifiable claim — which is exactly what the ALS-Cadence comparison needs
before it means anything.


---

## 31. THE THREE INVALID G1 ATTEMPTS, AND THE INVESTIGATION THEY SUPERSEDED

Section 30 records a G1 pass. It was not the first attempt, and the earlier
attempts are kept here so the reasoning history is not replaced by the
successful rerun.

### 31.1 Attempt 1 — contended

The `recall` suite was run on the 0.95.0 checkout while the `reversal` runner
(11 worker processes) and the E2-R D600 arms were also running: 24 python
processes on a 12-core host.

| | |
|---|---|
| metric paths exact | 513 / 923 |
| gate vectors agreeing | 36 / 39 condition-founder pairs |
| every rerun founder | `capped: true` |
| upstream's founders | 60.4 / 73.1 / 51.0 s, `capped: false` |
| run 0 vs run 1 | 137 of 468 common paths differ, in the form `0.4375 -> 0.0` |

The tell-tales said the runs were **cut off**, not different: at every
disagreeing condition our side had `attempted = 0/192`; 169 published metric
paths had no counterpart (the bookkeeping for rows never reached); and the
run-to-run differences had the form "a path evaluated in one run and not
evaluated in the other". A wall-clock cutoff makes completion depend on
machine load, so the nondeterminism probe was measuring the cap.

### 31.2 Attempt 2 — isolated, and still invalid

With the machine to itself and every founder still capped, contention was
eliminated as the cause. The protocol caps each founder at 900 seconds of wall
clock, and our founders exceeded it while upstream's took ~60 s. Two
hypotheses were tested and eliminated:

- **thread thrash**: setting all four thread variables to 1 - the upstream's
  own declared configuration - moved a founder from 44.5 s to 40.9 s. An 8%
  gain, not the missing 15x.
- **numba**: the upstream's own `fast` extra, whose fused settling kernel
  states that it "keeps the NumPy's loop's bits". It engages only when no
  trajectory or settlement recording is requested (`Brain._solves_compiled`
  requires `_solves_alone()`), and this suite records traces for its audit. On
  a reduced protocol it made the run *slower* (142.7 s vs 40.9 s) because JIT
  compilation dominates a short run.

### 31.3 The investigation that was SUPERSEDED

An intermediate scan reported that the receipt's producing code state was
**not present in the upstream's released history**. That conclusion was
**wrong**, and the record keeps it with the reason it was wrong:

- the scan checked only the commits that touched `src/cadence/brain.py`
  (99 of 632) rather than the whole history;
- it compared **truncated digest prefixes** (20 hex characters) instead of
  full digests;
- it required the library files alone, so a commit that matched the library
  but not the benchmark's working-copy runner was missed.

**What corrected it:** a full scan of all 632 commits against all 55 library
files named by the receipt's own source manifest, matching full sha256
digests. It finds **exactly one** commit: `3aa93ad39ddd1cdba546d6fbadc21eedbb905b37`
(2026-10-08), whose 57 source-manifest entries - library **and** runner -
match the receipt exactly. The commit is in the released history (first
released in `v0.78.0`).

The same full-scan method then found the `reversal` receipt's producing commit
(`45e48cf9...`, released in v0.75.0-v0.77.0) and established that the
`local_equilibrium` receipt's producing state is genuinely **not** in the
released history - a difference of kind, now recorded as its own finding
rather than as a reproduction failure.

### 31.4 The rules the invalid attempts produced

1. **A capped run is an incomplete run.** The receipt's `capped` flag is
   checked *before* any metric comparison; a capped rerun is reported as
   `NOT COMPARABLE (CAPPED)`, never as a pass and never as a failure.
2. **The wall-clock budget is part of the protocol.** A reproduction that does
   not fit inside it is void; the environment difference (BLAS, OS, library
   version) belongs in the record.
3. **Nothing heavy may share the machine with a benchmark run.**
4. **A receipt must be reproduced with the code state that produced it**, and
   that state is identified by digest, not by a version string.
5. **Failed attempts are preserved**, not overwritten: their verdicts and
   diagnoses sit beside the later attempt.

These rules are now in the preregistration (sections 9.3-9.5), in the harness
(it enforces them), and in the project skill.


---

## 32. CADENCE `local_equilibrium`: TWO VERDICTS PASS, THE THIRD IS UNVERIFIABLE

### 32.1 The suite does not run at either end of the version range

This suite calls `Brain(graph, model, efficacy=..., bias=...)`. That signature
does not exist at either end of the released history:

| code | what happens |
|---|---|
| 0.95.0 (`d4a2cd0`) | `TypeError: Brain.__init__() takes 2 positional arguments but 3 were given` |
| 0.77.0 (`3aa93ad3`) | `TypeError: Brain.__init__() got an unexpected keyword argument 'efficacy'` |
| **2026-09 era (`a8c0b04`)** | **runs** - the commit that introduced the suite, with its NumPy verifier |

So the suite is unrunnable at the current HEAD while being perfectly runnable
at an older commit. `git log --all -S"efficacy" -- src/cadence/brain.py` finds
the era in one command. The protocol file at `a8c0b04` is already identical to
the shipped one (no substitution needed), and the run happens in a disposable
worktree, so the upstream clone is never written to.

### 32.2 The verdicts

| verdict | result | evidence |
|---|---|---|
| **local reproducibility** | **PASS** | two independent runs, **435 / 435** numeric paths exactly equal, worst deviation **0.0** (199.9 s and 206.4 s) |
| **protocol conformance** | **PASS** | protocol digest matches, the run's protocol object equals the shipped receipt's, the seed set matches |
| **historical reproduction** | **UNVERIFIABLE** | the shipped receipt pins 46 source hashes and **no commit in the released history matches that state** (630 candidate commits checked) |

Strict `G1`: **NOT COMPARABLE (historical reproduction unavailable)** - not a
failure, and not a pass.

### 32.3 The informative comparison, and what differs

Our 2026-09-era run against the shipped receipt (reported as informative, not
as reproduction): **312 / 435 exact, 428 / 435 within 5%**, worst relative
deviation 1.388 at
`/seeds[3]/gradient_audit/coordinates[0]/absolute_error`.

Of 3572 comparable numeric leaves, 605 differ. The differences are almost
entirely numerical, not behavioural:

| field | n | max deviation |
|---|---:|---:|
| `absolute_error` (finite-difference gradient audit) | 42 | 1.388 |
| every other differing field (`probabilities`, `cross_entropy`, `implicit`, ...) | 563 | **0.000** at the reported precision |

The large deviations are confined to finite-difference gradient-audit
residuals, which are the most numerically sensitive quantities in the receipt
and are expected to move between two different code states. The accuracy-like
quantities agree to the last digit.

### 32.4 The competence signal

The upstream's own predeclared acceptance criterion for this suite was **not
met** in the shipped result (`predeclared_acceptance_met: false`), and our run
does not meet it either. So this suite's G2 answer is already available:
**Cadence does not demonstrate the equilibrium property this suite claims to
test**, on the upstream's own criterion and on our own run.

That is the second suite in which Cadence's published result is a *failure*
that reproduces faithfully. The pattern is now consistent across two suites
and three properties: the reproduction machinery works, and the capability
claims are not supported by the upstream's own results.


---

## 33. CADENCE `reversal`: THREE VERDICTS, KEPT INDEPENDENTLY

### 33.1 The three verdicts (none of them collapses into the others)

| verdict | result | evidence |
|---|---|---|
| **local reproducibility** | **PASS** | the two repetitions are identical row-wise **and** gate-wise, and each produces the identical comparison against the published receipt |
| **historical reproduction - the suite's DECISION** | **PASS (exact)** | **46 / 46** gate paths exactly equal, worst deviation **0.0**, and the suite's own published `passed: true` matched |
| **historical reproduction - the individual TRAJECTORIES** | **PARTIAL** | **17 525 / 17 749** row metrics exactly equal (98.7%); 224 differ, 162 by more than 1%; 20 paths present only in the rerun and 16 only in the published |

Supporting facts: the evaluated code is the receipt's own state (**56/56**
source-manifest digests match), the protocol bytes are identical, `frozen_protocol`
is true, and the life set is identical (500 lives: seeds 500-509, all 10 arms,
all 5 exposures).

The strict `G1` field keeps the strict reading and is **not** a pass.

### 33.2 The divergence is behavioural, and it is confined to one arm

All 37 divergent rows are in the **`defaults` arm**; no other arm diverges at
all. `defaults` is the arm that uses the library's released default operating
point rather than the protocol's tuned point, so it is the arm most exposed to
a difference in numerical behaviour. Example: life (defaults, 100, 500) - the
published run reverses 50 times with `stable 0.208` and `witnesses 2`; ours
never reverses (`flip 0, stable 0, witnesses 0`).

**The cause is not established.** A difference in execution environment is the
**leading hypothesis, not a proven cause**. The environment difference is
larger than a patch version: numpy 2.5.3 requires Python >= 3.12, so the
upstream's environment (python 3.13.0, numpy 2.5.3, macOS arm64) cannot be
constructed on our python 3.11 at all. The controlled experiment that can
settle it - slice, factors and decision rules fixed in advance - is
preregistered in section 9.7 of the benchmark preregistration and is reported
in section 34.

### 33.3 The capability picture across the three suites

| capability | recall | reversal | local equilibrium |
|---|---|---|---|
| local reproducibility | **PASS** (2 runs, identical) | **PASS** (2 runs, identical) | **PASS** (2 runs, **435/435** exact) |
| protocol conformance | **PASS** (digest, seeds, path sets) | **PASS** (life set, protocol bytes) | **PASS** (digest, protocol object, seed set) |
| historical reproduction - decision | **PASS (exact)** (624/624 metrics, gates identical) | **PASS (exact)** (46/46 gate paths) | **UNVERIFIABLE** (the producing code state is not in the released history) |
| historical reproduction - trajectory | **PASS (exact)** | **PARTIAL** (98.7%) | **UNVERIFIABLE** |
| **competence (the suite's own criterion)** | **FAIL** - 3 of 39 condition-founder pairs pass; intact accuracy 0.458-0.500 against a gate of 0.8 | **PASS** - the published gates pass, and the decision reproduces | **FAIL** - the upstream's own predeclared acceptance was **not met** (in the shipped receipt and in ours) |
| **trajectory robustness across environments** | not applicable - exact | **FAIL** - lives diverge materially | not established |

Cadence cannot be evaluated as one undifferentiated capability: its recall is
weak at the tested horizons, its reversal benchmark carries a positive
published decision, and its local-equilibrium criterion was not met by the
upstream's own result.

### 33.4 G2 has three parts, and the reversal result answers them differently

| G2 question | reversal's answer |
|---|---|
| **suite-level competence** - does Cadence satisfy the published reversal gates? | **yes** - the gates pass, and the decision reproduces exactly |
| **trajectory robustness** - does it produce the same behavioural outcomes in a different execution environment? | **no** - a minority of lives diverge materially |
| **local reliability** - does the implementation produce consistent outcomes in the evaluated environment? | **yes** - across two independent 500-life repetitions |

The divergence finding is retained in the G2 record; it is not absorbed by the
reproduced gate decision.

### 33.5 The evidence-handling incident

Recorded in `provenance/REVERSAL_EVIDENCE_INCIDENT.md`, with digests and
timestamps. In short: a `--reuse` ordering bug deleted the 500-life run-0
receipt, which was never committed and is therefore unrecoverable. The
**analytical** evidence survived in the job's first complete verdict, which
holds run 0's full comparison; the **raw** evidence is being regenerated as
new evidence with its own timestamp and digest, and the record does not claim
it is a restoration of the deleted file. No result was lost: run 0 and run 1
produce identical counts against the published receipt.


---

## 34. IPC CONFORMANCE, AND THE BOUNDARY OF WHAT IT ESTABLISHES

### 34.1 The boundary, stated first

**15/15 establishes conformance of the protocol and of the tested mock
participants. It does NOT establish conformance of a real Cadence-to-ALS
integration.** That is what the eventual G3 work must establish, and it cannot
be inferred from this result.

### 34.2 What was built

| artefact | what it is |
|---|---|
| `prototypes/cadence_ipc/protocol.py` | the envelope (schema_version, type, id), the twelve message types, the error codes, newline-delimited JSON framing |
| `prototypes/cadence_ipc/mock_agent.py` | a Cadence-side stand-in: settlement records, refusal rather than a guess, teach-gating, seed reproducibility, clean shutdown; its own state never crosses the wire |
| `prototypes/cadence_ipc/mock_host.py` | an ALS-side stand-in: teacher discipline, own-split baseline, per-arm identifiability gate on that arm's own split, per-step settlement and refusal records, wait-for-exit, refusal as data |
| `prototypes/cadence_ipc/conformance.py` | all fifteen checklist items of protocol section 6, with the evidence for each |

No Cadence source is imported and the ALS tree outside this directory is not
touched. The verdict is in `prototypes/results/cadence_ipc_conformance.json`.

### 34.3 Two checks are tested negatively, because a check that cannot fail guards nothing

- **Identifiability must reject a leaky arm.** The gate must FAIL on an arm
  whose features encode the answer and PASS on one whose features do not.
  Without this, an integration result could be an information-leak artefact
  that looks like a capability.
- **A missing capability must terminate the run.** The host must STOP when the
  agent does not advertise a required capability, rather than proceed with a
  reduced configuration and produce results that look valid.

The per-step refusal requirement is enforced separately: a refused step must
carry **no action** (a refusal is never converted into a guess), while the
steps the agent could settle still act.

### 34.4 Three bugs the suite found in my own mocks - kept in the development record

Protocol documentation alone is insufficient: an implementation can violate its
own specification in ways that ordinary happy-path tests miss.

| bug | what the happy path missed |
|---|---|
| the envelope validator rejected the protocol's own **reply types** | every episode-driven check failed at the first reply, with a confusing "unknown message type" |
| the agent **died** on a malformed message instead of answering with the specified error code | the two error-handling checks read an empty pipe and raised `JSONDecodeError` |
| the refusal trigger keyed on an observation value that **never occurs** | the refusal check failed while every other check passed - a trigger that could never fire |

The refusal check was then tightened to look **per step** rather than per
episode, after the first version asserted the wrong thing (that no step ever
acts, which is false for the steps that do settle).

### 34.5 The three records of the reversal incident

| record | state |
|---|---|
| the original run-0 raw receipt (500 lives) | **unrecoverable** - deleted by the `--reuse` ordering bug, never committed |
| the original **analytical** verdict | **preserved** - `cadence_bench_reversal_raw1.json`, holding run 0's complete comparison against the receipt |
| the **regenerated** run-0 receipt | **new evidence**, independently timestamped and hashed - not a restoration of the deleted file |

The regenerated run also supplies a control the original did not have: it ran
while the IPC conformance suite was competing for the machine, and it produced
the **identical** comparison counts against the published receipt as the
original isolated run. So the divergence is not an artefact of machine load -
it is a property of the evaluated environment, not of contention.

### 34.6 The operational failure, recorded as such

The regenerated run took **91 minutes** against the original's 77. That is an
**operational failure to maintain resource isolation** - I ran the IPC
conformance suite, which spawns many agent subprocesses, alongside a benchmark
run, which is exactly the rule the earlier failed attempts produced. It is not
a scientific failure, but it is also not a clean run, and it is not treated as
one: the original 77-minute run was the isolated one, and the regenerated run
is labelled as having run under contention.


---

## 35. THE CONTROLLED DIAGNOSIS: THE LEADING HYPOTHESES ARE INSUFFICIENT

The probe was preregistered in section 9.7 of the benchmark preregistration -
slice, factors and decision rules fixed in advance - and was run on a clean
machine.

### 35.1 The result

| configuration | python | numpy | workers | lives | exactly equal to the published | differing |
|---|---|---|---:|---:|---:|---:|
The complete 2x2:

| **A** | 3.11.15 | 2.4.3 | 11 | 20 | 6 | **14** |
| **B** | 3.13.3 | **2.5.3** | 11 | 20 | 6 | **14** |
| **A** | 3.11.15 | 2.4.3 | **1** | 10 | 3 | **7** |
| **B** | 3.13.3 | **2.5.3** | **1** | 10 | 3 | **7** |

And the cross-configurations:

| comparison | differing values on the common lives |
|---|---|
| A (workers 11) vs **B** (python 3.13, numpy 2.5.3, workers 11) | **0** |
| A (workers 11) vs A (**workers 1**) | **0** |
| A (workers 1) vs **B** (workers 1) | **0** |

**The four-way reading, applied:**

| result | what it would establish |
|---|---|
| environment changes trajectories; parallelism does not | - |
| parallelism changes trajectories; environment does not | - |
| both matter | - |
| **neither matters** | **the leading hypotheses are insufficient; other sources of variation must be investigated** |

So: **neither the tested software-version component of the environment nor the
execution scheduling changes a single value.** The upstream's own python 3.13
and numpy 2.5.3 - and, incidentally, a different OpenBLAS build (0.3.34
against 0.3.31) - produce **bit-identical** trajectories to our python 3.11
and numpy 2.4.3.

### 35.2 Two explanations refuted by the data

**The floating-point cascade is refuted.** If the divergence were a last-bit
difference amplified by compounding, the *first* difference in each life would
be at machine precision. It is not:

| | value |
|---|---:|
| lives whose first difference is a value change | 14 of 14 |
| smallest first difference | 0.0001 |
| median first difference | **0.0102** |
| largest first difference | **0.158** |
| first differences below 1e-9 relative | **0** |

The first recorded quantity in every divergent life already differs materially,
in `executed_probability`. That is a **structural** difference in how the life
begins, not a numerical wobble that then diverges.

**The gate-threshold explanation is refuted.** If the lives flipped because
they sat on a threshold, they would sit close to one. They do not - the
published gate is `final >= 0.9`, and:

| | mean distance of the published `final` values from the gate |
|---|---:|
| divergent lives | 0.3564 |
| non-divergent lives | 0.3433 |

The divergent lives are, if anything, slightly *farther* from the gate.

### 35.3 What remains, and the next test

With the software versions, the BLAS build, the worker count, the gate
threshold and the floating-point cascade all excluded, the remaining
candidates are platform-level (the OS, the architecture, the platform's
libm, the numpy wheel build) or upstream-side.

The upstream published **two** confirmation receipts from consecutive days with
the same code and the same protocol - `confirmation-2026-10-05` (seeds
300-309) and `confirmation-2026-10-06` (seeds 500-509) - which makes a
second like-for-like target available: running the `defaults` arm with seeds
300-309 under our environment and comparing it with the 2026-10-05 receipt
tests whether our divergence is a stable property of this platform or whether
the upstream's own two runs disagree with each other. That test is running.

**The consequence for the programme is unchanged by this outcome.** The
trajectory-robustness limitation stands, its cause is still open, and
criterion C8 of the G3 authorisation criteria (the caveat travels with the
result) applies unchanged.


---

## 36. THE SECOND UPSTREAM RECEIPT, A PROVENANCE FINDING, AND THE AUTHORISATION DECISION

### 36.1 The second target, and why it is confounded

The upstream published two confirmation receipts from consecutive days with the
same protocol and the same declared version:

| receipt | seeds | cadence | python | numpy |
|---|---|---|---|---|
| `confirmation-2026-10-05.json.gz` | 300-309 | 0.74.0 | 3.13.0 | 2.5.3 |
| `confirmation-2026-10-06.json.gz` | 500-509 | 0.74.0 | 3.13.0 | 2.5.3 |

Our run of the `defaults` arm with seeds 300-309, compared with the 2026-10-05
receipt, matched **0 of 20** lives (against 6 of 20 for the 2026-10-06
receipt). Neither side has a crashed life, so the comparison is not an artefact
of error rows.

**That comparison is confounded, and the confound is itself the finding.** The
two receipts pin **different digests for four files**:

| file | 2026-10-05 | 2026-10-06 |
|---|---|---|
| `cadence/arousal.py` | `d0ae29ee513e` | `2165d1e5a726` |
| `cadence/generic.py` | `3e6276260a9e` | `f756026d991f` |
| `cadence/plasticity.py` | `6c198a0434fb` | `0570aeec42b9` |
| `odour_nursery.py` | `3b2fd1156691` | `1c0ea02da665` |

52 of the 56 pinned files are identical; **four differ, including three
library files** (`arousal`, `generic`, `plasticity`) - exactly the kind of
file that changes behaviour. So the upstream published two "confirmation"
receipts under the **same version string, 0.74.0, from different code
states**. The 2026-10-05 receipt cannot serve as a platform cross-check,
because it was produced by different code.

**Consequences, stated precisely:**

1. **`cadence: 0.74.0` is not a unique state.** A version string does not
   identify a receipt's code; the source manifest does. This is the same
   lesson as the recall suite's producing commit, now found inside a single
   version line.
2. Our reproduction remains valid: it uses the 2026-10-06 receipt's own code
   state, matched **56/56**, and compares against that same receipt ✓.
3. The platform question is **still open**. The clean test would be to find
   the 2026-10-05 producing commit, reproduce THAT receipt here, and ask
   whether our reproduction of it diverges in the same way. That is a further
   77-minute repetition plus a history scan, and it is the next step, not a
   result.

### 36.2 The divergence diagnosis, as it stands

| candidate cause | status |
|---|---|
| python / numpy version | **excluded** - 0 differing values between configurations A and B |
| BLAS build (OpenBLAS 0.3.31 vs 0.3.34) | **excluded** - same result, included in the A/B comparison |
| execution scheduling (1 vs 11 workers) | **excluded** - 0 differing values |
| machine load / contention | **excluded** - the regenerated run under contention produced identical comparison counts |
| floating-point cascade | **refuted** - the first difference in every divergent life is material (median 0.0102, max 0.158), none below 1e-9 |
| proximity to the published gate threshold | **refuted** - divergent lives are no closer to the 0.9 gate (0.3564) than non-divergent ones (0.3433) |
| hash/random-seed nondeterminism | **excluded** - two independent processes agree exactly |
| **platform-level numerics (OS, architecture, libm, wheel build)** | **open** - the leading remaining hypothesis |
| **upstream-side code-state sensitivity** | **open** - the 2026-10-05 receipt shows a same-version, different-code state whose behaviour may be the real story |

### 36.3 The authorisation decision

**G3 is NOT authorised.** The decision follows the criteria fixed in advance
in section 9.8 of the preregistration, and the criteria are not met:

| criterion | status |
|---|---|
| C1 compare against ALS alone **and** ALS+Icarus | not attempted - no arm exists |
| C2 the split's own majority-class baseline | machinery exists and is tested |
| C3 identifiability gate per arm, on that arm's own split | machinery exists and is tested |
| C4 teacher discipline | machinery exists and is tested (15/15 conformance) |
| C5 refusals carried through as refusals | machinery exists and is tested |
| C6 separate processes, no combined distributable | architecture fixed, not exercised |
| C7 the gain survives the delay and intensity axes | not attempted |
| C8 the trajectory-robustness caveat travels with the result | **the caveat is now stronger than a caveat: the cause is open** |

The "revisit" branch of section 9.8 does not apply: the probe did **not** show
that the upstream's software configuration reproduces the published
trajectories exactly - it showed that no tested software configuration changes
them, and that the cause lies elsewhere.

**What the decision is based on, in one line:** of three candidate
properties, one passes its suite's competence criterion (`reversal`), two fail
(`recall`, `local_equilibrium`), and the one that passes carries an
unexplained cross-environment trajectory limitation that is **confined to the
arm built on the library's released defaults** - which is to say, the part of
Cadence that would most plausibly be relied on in an integration is the part
whose behaviour diverges from the published reference in a way that is still
unexplained.

**What G3 would still have to establish if it were authorised:** incremental
value over ALS alone **and** over ALS+Icarus on a task where ALS alone is
insufficient, with the split's own baseline, the identifiability gate per arm,
the teacher discipline, refusals as data, and the result surviving the delay
and intensity axes. Nothing about the current evidence establishes any of
that, and the IPC conformance result establishes only that the interface
would be ready - not that the component contributes anything.


---

## 37. THE 2026-10-05 RECEIPT: ITS ORIGIN RESOLVED, AND THE STANDING PROVENANCE RULE

### 37.1 The characterisation, corrected

The result is **deterministic local behaviour with unexplained historical
trajectory divergence**. It is *not* established that the behaviour is
inherently non-portable: divergence has been demonstrated across one tested
historical reference (the published receipt) and one local environment, not
across every possible platform. The earlier phrasing in section 36.3 - "the
part whose behaviour is least portable" - overstated it and is corrected here.

What is established:

| question | finding |
|---|---|
| does the python/numpy version explain the divergence? | no |
| does the worker count explain it? | no |
| does their interaction explain it? | no |
| does machine contention explain it? | no |
| does the tested BLAS difference explain it? | no |
| **is the divergence reproducible locally?** | **yes - it is a stable difference, not instability** |

### 37.2 The 2026-10-05 receipt's origin is resolved

Its source manifest (56 files) matches **exactly one** commit in the released
history:

| | |
|---|---|
| **producing commit** | **`5af776ba49b5d7b88c8f0abb1bae42ec5f35d275`** |
| date | 2026-10-05 21:52:52 +07:00 |
| subject | *Eligibility fades through routine moments; source-bound receipts; second freeze* |
| library version there | **0.74.0** - the receipt's own declaration |
| released in | v0.75.0, v0.76.0, v0.77.0, v0.78.0 |
| protocol digest at that commit | `0a5f2b4e...` - **byte-identical to the receipt's `protocol_sha256`** |

And a second fact fell out of the scan: **the 2026-10-05 receipt carries its
own protocol digest**, `0a5f2b4e...`, which differs from the 2026-10-06
receipt's `2f60a496...`. So the two "confirmation" receipts differ in **three**
respects - the version string is the same, while the source state and the
protocol both differ.

That is what makes the second receipt a genuine second experiment rather than
a duplicate, and it is being reproduced now at its own producing commit with
its own protocol file.

### 37.3 The standing provenance rule

**A receipt's identity is the tuple**

> **version + producing commit + source-manifest digests + protocol digest +
> execution environment**

and **the version is the weakest element of it**. Two receipts in this project
carry the same `cadence: 0.74.0` while pinning different source states *and*
different protocols. A version string does not establish experimental
provenance; the source manifest does, and the protocol digest says which
question was asked.

This is now a permanent rule for the project, not a Cadence special case, and
it is recorded in the benchmark preregistration and in the project skill.

### 37.4 The remaining sequence, with exit conditions

| priority | task | exit condition | state |
|---|---|---|---|
| 1 | find the 2026-10-05 producing commit | exact source-manifest identification | **done** - `5af776ba...`, one commit, 56/56 |
| 2 | reproduce the 2026-10-05 receipt | independent comparison against that receipt | **running** (2 repetitions, ~78 min each) |
| 3 | real-participant IPC conformance | Cadence's actual `step` and `settlement` semantics satisfy the protocol | pending |
| 4 | reconsider G3 | explicit reassessment against section 9.8 | pending |

**Either outcome of priority 2 is useful.** If the 2026-10-05 receipt
reproduces exactly, the earlier divergence is associated with the difference
between the two published source states rather than with the tested platform
factors. If it does not, the cause remains open - and now we will have a
second, differently-produced receipt that diverges in the same way, which
would be a much stronger statement about the platform.


---

## 38. REAL-PARTICIPANT IPC CONFORMANCE: 9/9 AGAINST AN ACTUAL CADENCE BRAIN

The mock suite established that the **protocol** and the tested mock
participants behave as specified. It did not establish that **Cadence's actual
`step` and `settlement` semantics** satisfy the protocol. That is what
`prototypes/cadence_ipc/conformance_real.py` does, and it is the exit
condition for priority 3.

### 38.1 What the real participant showed

| check | result |
|---|---|
| rejects an unknown `schema_version` with `unsupported_version` | **PASS** |
| rejects an unknown message type with `unsupported_message_type` | **PASS** |
| echoes every `id` exactly | **PASS** |
| advertises the capabilities it implements | **PASS** |
| returns a settlement record with **every** protocol field | **PASS** |
| forwards neither teacher nor reward on a non-teaching step | **PASS** |
| reports an unqualifiable step as a **refusal with no action** | **PASS** |
| reproducible from the seed alone | **PASS** |
| exits cleanly on `shutdown` | **PASS** |

### 38.2 The mapping that made it work

Cadence's own settlement report carries **exactly** the protocol's certificate
fields - `qualified`, `row_qualified`, `residual`, `max_residual`, `steps`,
`budget`, `tolerance`, `damping_halvings` - so the protocol was written against
the real API, not against a guess.

Two protocol semantics needed a real decision:

- **There is no training/inference switch in Cadence.** A step learns from a
  reward event and from a teacher label. So the protocol's `teach` flag is
  honoured by forwarding **neither** a reward nor a teacher on a `teach: false`
  step - that is what makes the step non-learning, and it is checked directly.
- **A refusal is a real Cadence outcome.** With a free-phase budget of one
  step the solver raises `RuntimeError: brain did not settle within 1 steps:
  residual=0.127202, tolerance=0.003; **no action issued**`. The adapter turns
  that into `refused: true` with no action and the settlement record attached -
  a refusal carried through as data, never converted into a guess.

The agent uses Cadence's public API only, imports it without copying any
source, and runs in its own process: no combined distributable, and the GPL
position is unchanged.

### 38.3 What this does and does not establish

**It establishes** that a real Cadence brain can be driven through the
protocol as specified, that its settlement semantics satisfy the certificate
the protocol requires, that the teach-gating is enforceable against the real
API, and that a refusal is representable without a guess.

**It does not establish** that Cadence contributes anything to SiR. It is
interface readiness, verified against the real participant - which is
precisely the distinction the authorisation decision rests on, and precisely
what the 15/15 mock result could not establish.


---

## 39. THE 2026-10-05 RECEIPT REPRODUCED: THE DIVERGENCE IS NOT SOURCE-STATE-SPECIFIC

Priorities 1 and 2 of the remaining sequence are closed: the 2026-10-05
receipt's producing commit was identified (`5af776ba`, pinned by source
manifest digests), and the receipt was reproduced - at the preregistered
scope (§9.10) - and compared with it.

### 39.1 The result, side by side

| | 2026-10-06 receipt (full) | 2026-10-05 receipt (scoped, 2 runs) |
|---|---|---|
| `defaults` arm reproduces exactly | **no** - 37 of 50 lives differ | **no** - 22 of 50 lives differ |
| `live` arm reproduces exactly | **yes** - 50 of 50 | **yes** - 50 of 50 |
| gate vectors identical, all exposures | **yes** | **yes** |
| published decision (`passed`) reproduced | **yes** | **yes** |
| locally reproducible across repetitions | **yes** | **yes** - 2 runs bit-identical per arm, overall and gates |

### 39.2 What the preregistered decision rules now say

§9.10 fixed the rules in advance. The `defaults` arm diverges against the
2026-10-05 receipt **as it did against the 2026-10-06 one**, so:

> **The trajectory divergence is not specific to either published source
> state. The platform-level explanation becomes the leading remaining
> hypothesis.**

Two independent source states, two published receipts, same behaviour: the
`defaults` arm's trajectories do not transfer to this host, while the `live`
arm and every gate do. Combined with the 2x2 environment x parallelism matrix
(python/numpy version and worker count both irrelevant), the remaining
candidates are the ones that differ between the upstream's machine and this
one and that were not isolated by the matrix - principally the BLAS/CPU
microarchitecture behind a different floating-point reduction order in a
compounding process.

### 39.3 The decision/trajectory split, now confirmed on two receipts

On **both** receipts the suite's published *decision* (`passed: true`) and all
gate vectors reproduce exactly, while the `defaults` arm's underlying
trajectories do not. That is the same split found on the 10-06 receipt alone,
now confirmed against a second source state: **the suite's conclusion is
reproducible; its detailed behavioural trajectories are not, on this host.**

### 39.4 Cost and honesty of the scope

The scoped reproduction ran 100 lives instead of 500 (arms `defaults` and
`live`, seeds 300-309, all five exposures, two repetitions), about 26 minutes
per repetition against an estimated 48 for the full 500-life set - a 3.8x
reduction, declared in advance as a **scope reduction**: the other eight arms
are not reproduced against the 10-05 receipt, and this is not a reproduction
of that receipt as a whole. It is a scoped test of the divergence question,
compared by (arm, exposure, seed) key rather than by row index.

### 39.5 Where this leaves the gates

| priority | task | status |
|---|---|---|
| 1 | find the 10-05 producing commit | **done** - `5af776ba`, manifest-pinned |
| 2 | reproduce the 10-05 receipt | **done** - scoped, locally exact, and it shows the same divergence |
| 3 | real-participant IPC conformance | **done** - 9/9 against an actual Cadence brain (§38) |
| 4 | reconsider G3 | **the only remaining item** - explicit reassessment against §9.8 |

G3 remains **unauthorised**, and the evidence for keeping it so is now
stronger rather than weaker: the reversal trajectory discrepancy is unexplained
across two source states, and the IPC conformance result (§38) establishes
interface readiness against the real participant without touching component
readiness.


---

## 40. CADENCE RECONNAISSANCE FORMALLY CLOSED — G3 REMAINS UNAUTHORISED

The reviewer's close-out is accepted in full. The authoritative summary now
lives in `docs/CADENCE_RECONNAISSANCE_CLOSEOUT.md`; this section records the
decision and the two distinctions that must survive it.

### 40.1 The decision

- The Cadence reconnaissance phase is **closed**. Cadence is retained as an
  isolated research candidate.
- **G3 (integration) remains unauthorised; §9.8 is not relaxed.** The strongest
  positive evidence is reversal competence, but it carries an unresolved
  trajectory discrepancy in the `defaults` arm — the arm most relevant to
  relying on Cadence's ordinary released behaviour. An isolated research arm
  could investigate the discrepancy in principle, but since §9.8 makes
  trajectory resolution or bounding a prerequisite, that experiment stays
  unauthorised until the prerequisite is met.
- Attention returns to **ALS and Icarus, whose frozen architecture is not
  changed** by anything in this phase.

### 40.2 The distinctions, made explicit

1. **Established vs hypothesised.** The evidence establishes an arm-specific
   reproducibility limitation — `defaults` trajectories do not transfer to
   this host, deterministically, against two independently identified source
   states, while `live` and every gate do. It does not establish the
   mechanism. Platform-level floating-point behaviour in a compounding process
   (the 2×2 matrix ruled out python/numpy and worker count) is the leading
   remaining hypothesis, not a proven cause.
2. **Interface readiness vs component readiness.** 9/9 real-participant IPC
   conformance shows the protocol accommodates Cadence's actual semantics. A
   component can implement an interface correctly and still be unsuitable for
   the system using it; IPC conformance resolves none of trajectory portability,
   recall competence, local-equilibrium competence, or incremental value over
   ALS.
3. **Three separate local-equilibrium properties.** Historical reproduction:
   unverifiable. Local reliability: pass. Competence: fail. Recorded
   separately, never conflated.

### 40.3 Permanent project rule

A version string alone is insufficient provenance (two `0.74.0` receipts pin
different source states). The minimum identity for any external evaluation is
**version + producing commit + source-manifest digests + protocol digest +
execution environment** — project-wide, not Cadence-specific.

### 40.4 Reopening conditions for Cadence

All three must be evidenced: (1) the `defaults`-arm discrepancy resolved or
bounded; (2) at least one competence beyond reversal decision-level; (3)
incremental value over ALS tested on a task where ALS alone is insufficient,
with the identifiability gate armed.
