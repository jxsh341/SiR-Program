# Stage 8: Unified Neural Architecture Report

**Project Directory:** `C:\Users\user\SIR program\`
**Script:** `prototypes/stage8_unified_architecture.py`
**Results:** `prototypes/results/stage8_unified_architecture.json`
**Report Status:** Complete — separate Stage 8 report (results also consolidated in main HYBRID_ARCHITECTURE_REPORT.md)

---

## 1. Objective

Stage 8 attempts **true architectural unification** — merging SiLIF spiking neurons, GNN message passing, LMU memory, and BPTT into ONE tightly coupled trainable model.

This was the reviewer's **Option B** (unified architecture), previously deferred in favor of Option A (modular integration, Stages 1-6). Stage 8 executes Option B to test whether end-to-end unification of all components outperforms the modular approach.

---

## 2. Architecture

### UnifiedNeuralArchitecture

Single model where all components share one parameter space and are trained end-to-end via BPTT:

| Component | Role | Implementation |
|-----------|------|----------------|
| **GNN Encoder** | Spatial processing | Graph attention-style message passing with `W_in` and `W_msg` |
| **SiLIF Neuron** | Spiking nonlinearity | Leaky integrate-and-fire with learnable `tau_mem`, `threshold`, `decay`, surrogate gradient |
| **LMU Cell** | Temporal memory | Legendre Memory Unit with fixed A/B matrices (orthogonalized), learnable input/output projections |
| **Readout Head** | Task output | MLP: `(hidden_dim * 2) → hidden_dim → num_classes` |

### Forward Pass (per timestep)

1. **GNN**: Encode graph structure → graph representation `[batch, hidden_dim]`
2. **SiLIF**: Process GNN output with recurrent spiking dynamics → `[batch, hidden_dim]`
3. **LMU**: Integrate SiLIF spikes over time → `[batch, hidden_dim]`
4. **Combined**: Concatenate SiLIF spikes + LMU output → `[batch, hidden_dim * 2]`
5. **Readout**: MLP → predictions `[batch, num_classes]`

All gradients flow through BPTT across all timesteps. No sub-network separation, no task-specific heads, no shared-state buffers — one unified parameter space.

---

## 3. Experimental Setup

| Parameter | Value |
|-----------|-------|
| Nodes per graph | 30 |
| Samples per task | 80 |
| Delay steps | 5 |
| Hidden dim | 64 |
| LMU order | 8 |
| Epochs | 30 |
| LR | 1e-3 |
| Gradient clipping | max_norm=1.0 |
| Seed | Per-task (42, 100, 200, 300) |

### Tasks Benchmarked

1. **Memory** — Long-delay recall (cue → delay → response)
2. **Perception** — Hub detection on structural graphs
3. **Reasoning** — Multi-cue XOR binding
4. **Adaptation** — Reversal learning (Phase A → Phase B → retention)

---

## 4. Results

### Cognitive Benchmark Scores

| Capacity | Best Acc | Chance | Score (0-1) |
|----------|----------|--------|-------------|
| Memory | 0.8125 | 0.50 | 0.6250 |
| Perception | 1.0000 | 0.50 | 1.0000 |
| Reasoning | 0.5000 | 0.50 | 0.0000 |
| Adaptation | 0.6154 | 0.50 | 0.2308 |
| **COGNITIVE INDEX** | | | **0.4639** |

### Per-Task Detail

**Memory:** 0.8125 best/final — LMU provides stable temporal memory within unified architecture.

**Perception:** 1.0000 best/final — GNN + SiLIF reliably detects hub nodes.

**Reasoning:** 0.5000 (chance) — Unified architecture fails XOR at delay=5. Unlike the hierarchical modular model (Stage 7, which achieved 0.7167 avg / 0.85 best), the single unified model cannot simultaneously locate random cue nodes AND integrate them temporally.

**Adaptation:** Phase A 0.6154, Phase B 0.6154, retention after B 0.3750 — Reversal learning works partially but shows forgetting (retention drops from 0.6250 to 0.3750). Unlike the context-gated modular approach (Stage 6, which showed zero forgetting), unified weights interfere when mappings flip.

---

## 5. Analysis: Unified vs Modular

| Capacity | Modular (Stage 7) | Unified (Stage 8) | Winner |
|----------|-------------------|-------------------|--------|
| Memory | 0.8125 | 0.8125 | Tie |
| Perception | 1.0000 | 1.0000 | Tie |
| Reasoning | 0.7167 avg / 0.85 best | 0.5000 (chance) | **Modular** |
| Adaptation | 0.6154 best, 0.0000 forgetting | 0.6154 best, 0.2500 forgetting | **Modular** |
| Cognitive Index | 0.4639 | 0.4639 | Tie |

### Key Finding

**Unified architecture underperforms modular on tasks requiring structural separation:**
- **Reasoning** fails because unified model can't separate spatial cue detection from temporal integration (hierarchical separation is essential).
- **Adaptation** shows forgetting because unified weights get overwritten when mapping flips (context-gated weight separation is essential).

**Unified architecture matches modular on tasks where separation isn't critical:**
- **Memory** — LMU works the same whether unified or modular.
- **Perception** — GNN works the same whether unified or modular.

### Conclusion

Stage 8 confirms the reviewer's recommendation: **Option A (modular integration) is superior to Option B (unified architecture)** for this problem domain. The components (SiLIF, GNN, LMU) are effective individually but need architectural separation to work together — context gating for conflicting mappings, hierarchical separation for spatial+temporal reasoning.

A truly unified model would need either:
1. Internal gating mechanisms that learn when to separate vs share weights, or
2. Architectural inductive biases that enforce separation (e.g., separate streams that merge only at readout)

---

## 6. Files

| File | Purpose |
|------|---------|
| `prototypes/stage8_unified_architecture.py` | Stage 8 experiment script |
| `prototypes/results/stage8_unified_architecture.json` | Stage 8 results |
| `STAGE8_UNIFIED_ARCHITECTURE_REPORT.md` | This report |

---

## 7. Bottom Line

Stage 8 demonstrates that **end-to-end unification of SiLIF + GNN + LMU is feasible but suboptimal** for multi-capacity cognitive tasks. The modular approach (Stages 1-6, Option A) outperforms unified (Option B) on reasoning and adaptation — the two tasks that most require architectural separation. Unified matches modular on memory and perception, where separation is less critical.

The reviewer's recommendation (Option A modular first, Option B unified later) is validated: modular integration should come first, and unified architecture should only be attempted with internal gating mechanisms that learn when to separate vs share.
