# SIR Program: Integration Options Analysis

## Objective
Merge **Project Icarus** (anatomically constrained spiking + local plasticity) with **Artificial Learning System** (GNN + continuous SSM + BPTT).

## Constraint
All work confined to `C:\Users\user\SIR program\`. No files outside this directory touched.

---

## Prototypes Built (all smoke-tested, all run)

| Option | Paper | File | Status |
|--------|-------|------|--------|
| **1** | SiLIF (arXiv:2506.06374) | `prototypes/option1_silif_neuron.py` | ✅ Runs |
| **2** | COS-GNN (arXiv:2404.01897) | `prototypes/option2_cos_gnn_bridge.py` | ✅ Runs |
| **3** | Global-Local HP (Nature Comm 2021) | `prototypes/option3_global_local_hp.py` | ✅ Runs |
| **4** | MSG / GSG Manifold Spiking GNN (NeurIPS 2024 / arXiv:2508.06793) | `prototypes/option4_manifold_spiking_gnn.py` | ✅ Runs (spike ratio 0 — threshold tuning needed) |

---

## Option 1: SiLIF Neuron (SSM-parameterized LIF)

**Paper:** arXiv:2506.06374 — "SiLIF: Structured State Space Model Dynamics and Parametrization for Spiking Neural Networks"

**Core idea:** Reparametrize AdLIF neuron using S4-style SSM parameters:
- Continuous-domain decay lambdas trained in log domain: `alpha = exp(-exp(lambda_log) * exp(dt_log))`
- Learnable discretization timestep `dt` (log domain)
- Logarithmic reparametrization for gradient stability
- Complex-valued variant (C-SiLIF) for oscillatory regimes

**Equations (from paper):**
```
u_t = alpha * (u_{t-1} - s_{t-1}) + (1-alpha) * (I_t - w_{t-1})
w_t = beta * w_{t-1} + a * u_{t-1} + b * s_{t-1}
s_t = H(u_t - theta)
```

**Integration path for Icarus + ALS:**
- Replace Icarus LIF neurons with SiLIF neurons
- SiLIF state (u, w) maps directly to ALS SSM state `s_t`
- GNN encoder output z_t → input current I_t
- Surrogate gradient (fast sigmoid) through spike for BPTT

**Pros:**
- Direct mathematical bridge between spiking LIF and continuous SSM
- SOTA on audio keyword classification (82.03% on SSC, 95.88% on GSC with delays)
- Gradient stability via log reparametrization (no exploding/vanishing)
- Code available: `github.com/Maxtimer97/SSM-inspired-LIF`

**Cons:**
- Still need to connect spiking GNN (Icarus) to continuous GNN (ALS)
- Doesn't address local plasticity vs BPTT conflict
- Single-neuron focus, not graph-native

**Best for:** Replacing Icarus neuron model with something SSM-compatible

---

## Option 2: COS-GNN Bridge (PDE Framework)

**Paper:** arXiv:2404.01897 — "Continuous Spiking Graph Neural Networks"

**Core idea:** Unify SNNs + CGNNs via PDE with dual time dimensions:
- SNN latency dimension `tau` (spike time steps)
- CGNN continuous time dimension `t` (ODE evolution)

**Proposition 4.1 (first-order):**
```
u_T^N = 2 * integral_0^{T-1} f( integral_0^N g(u_y^x, x) dx ) dy
        + integral_{T-1}^{T} f( integral_0^N g(u_y^x, x) dx ) dy
```
Where `g` = SNN dynamics (latency), `f` = CGNN dynamics (continuous time).

**Second-order variant (COS-GNN-2nd):** Higher-order spike representation to mitigate information loss from binarization. Gradient bounds proven:
```
|dL/dW_l| <= bound depending on T * Delta t
|dL/dW^k| <= bound depending on N * Delta tau
```
Gradients remain globally bounded as long as `Delta t ~ T^{-1}` and `Delta tau ~ N^{-1}`.

**Integration path for Icarus + ALS:**
- Icarus spiking neurons = `g` (latency dimension)
- ALS SSM/GNN = `f` (continuous time dimension)
- GNN encoder produces `z_t` at each continuous time step
- Spiking neurons process spikes over latency N at each t
- Output = integrated spike representation fed to CGNN ODE

**Results from paper:** COS-GNN-2nd achieves 83.7% on Cora, 75.2% on Citeseer, 79.6% on Pubmed — competitive with GRAND (83.6%), GraphCON-GAT (83.2%)

**Pros:**
- **Designed exactly for SNN + continuous GNN fusion** — matches our architecture
- Dual-time formulation naturally separates spiking (Icarus) from continuous (ALS)
- Theoretical gradient stability guarantee
- Second-order variant handles SNN information loss

**Cons:**
- Complex PDE formulation; numerical implementation is nontrivial
- Doesn't natively preserve anatomical constraints (fixed connectome)
- Doesn't address local plasticity vs BPTT

**Best for:** Core architectural fusion of spiking + continuous SSM

---

## Option 3: Global-Local Hybrid Plasticity (HP)

**Paper:** Nature Communications 2021 — "Brain-inspired global-local learning incorporated with neuromorphic computing" (Wu et al.)

**Core idea:** Two weight branches per connection:
- `w_GP`: updated by global BPTT (error-driven, top-down)
- `w_LP`: updated by local plasticity (correlation-driven, spike-timing based)
- Meta-learning decouples the two via bilevel optimization

**Architecture:** Each HP unit has `w_GP` (BPTT) + `w_LP` (local plasticity), acting on different weight parts/time scales.

**Local plasticity rule (three-factor):**
```
delta_w_LP = eta_LP * eligibility_trace * modulatory_signal
eligibility = decay * eligibility + (1-decay) * pre * post * gate
```

**Integration path for Icarus + ALS:**
- ALS BPTT branch trains GNN + SSM weights globally (`w_GP`)
- Icarus local plasticity updates spiking synapses locally (`w_LP`)
- Meta-learner balances the two update rules
- Different weight parts / time scales for each branch

**Pros:**
- **Directly addresses the BPTT vs local plasticity conflict** — our core training problem
- Implemented on Tianjic neuromorphic hardware (proven in practice)
- Demonstrated on few-shot learning, continual learning, fault tolerance
- Meta-learning automatically balances global/local

**Cons:**
- Bilevel optimization complexity
- Need to adapt to graph topology (not natively graph-based)
- Two weight sets double memory

**Best for:** Training the merged system — resolves Icarus local plasticity + ALS BPTT coexistence

---

## Option 4: MSG / GSG Manifold Spiking GNN

**Papers:** NeurIPS 2024 (MSG), arXiv:2508.06793 (GSG)

**Core idea:** Spiking GNN on Riemannian manifolds:
- Graph structure encoded in hyperbolic/hyperspherical geometry
- Spiking neuron on manifold with diffeomorphism
- **Differentiation via Manifold (DvM)**: replaces BPTT/surrogate gradients
- Recurrence-free backward pass via manifold differentiation
- Spike trains + manifold representations forwarded in parallel

**Key equation (DvM):** Gradient computed through forward pass on manifold, not backward through spikes:
```
DvM avoids: surrogate gradient, BPTT recurrence, gradient vanishing/explosion
```

**Integration path for Icarus + ALS:**
- Icarus anatomical constraints → manifold geometry (fixed connectome = manifold structure)
- ALS GNN → manifold-valued GNN encoder
- Spiking neurons live on manifold; gradients via DvM
- Local plasticity in tangent space of manifold

**Results from paper:** MSG achieves 26.95 error on one dataset vs 77.07 for SpikeGT, with 0.047s latency vs 1.090s

**Pros:**
- **Graph + spiking native** — both repos are graph-based
- Anatomical/geometric constraints native (fixed connectome maps to manifold)
- DvM replaces surrogate gradients entirely — avoids BPTT latency
- Energy efficient (1-bit spikes on manifold)

**Cons:**
- Replaces surrogate gradients entirely — may not fit if you want to keep surrogate gradient approach
- Complex Riemannian geometry implementation
- Doesn't natively integrate continuous SSM state

**Best for:** If you want to replace the entire training approach with manifold-based differentiation

---

## Comparative Decision Matrix

| Criterion | Option 1 (SiLIF) | Option 2 (COS-GNN) | Option 3 (Global-Local HP) | Option 4 (Manifold MSG) |
|-----------|-----------------|-------------------|---------------------------|------------------------|
| Spiking + continuous fusion | ⭐⭐⭐ (neuron level) | ⭐⭐⭐⭐⭐ (PDE framework) | ⭐⭐ (weight branches) | ⭐⭐⭐ (manifold) |
| Graph topology | ⭐⭐ (not native) | ⭐⭐⭐⭐ (CGNN) | ⭐⭐ (generic layers) | ⭐⭐⭐⭐⭐ (manifold GNN) |
| Anatomical constraints | ⭐⭐ | ⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ (fixed manifold) |
| Local plasticity | ⭐ | ⭐ | ⭐⭐⭐⭐⭐ (core feature) | ⭐⭐ |
| BPTT compatibility | ⭐⭐⭐⭐ (surrogate grad) | ⭐⭐⭐⭐ (PDE + autodiff) | ⭐⭐⭐⭐ (dual branch) | ⭐ (DvM replaces BPTT) |
| Gradient stability | ⭐⭐⭐⭐ (log reparam) | ⭐⭐⭐⭐⭐ (proven bounds) | ⭐⭐⭐ (meta-learning) | ⭐⭐⭐⭐ (DvM) |
| Implementation complexity | ⭐⭐⭐ (moderate) | ⭐⭐ (complex PDE) | ⭐⭐⭐ (moderate) | ⭐ (complex geometry) |
| Code available | ✅ SSM-inspired-LIF | ❌ (paper only) | ❌ (paper only) | ✅ anonymous MSG repo |

---

## Recommended Integration Strategy

**Phase 1 — Neuron-level bridge (Option 1 + Option 2):**
1. Replace Icarus LIF with SiLIF neurons (Option 1) — makes spiking dynamics SSM-compatible
2. Wrap SiLIF in COS-GNN PDE framework (Option 2) — couples spiking latency with continuous SSM time
3. GNN encoder (ALS) → SiLIF input current → spike representation → continuous graph evolution

**Phase 2 — Training resolution (Option 3):**
1. Add Global-Local HP weight branches (Option 3)
2. `w_GP` branch: BPTT through GNN + SSM (ALS side)
3. `w_LP` branch: local three-factor plasticity on spiking synapses (Icarus side)
4. Meta-learner balances the two

**Phase 3 — Optional: Replace surrogate gradients (Option 4):**
1. If surrogate gradient/BPTT proves unstable, migrate to DvM manifold differentiation
2. Fixed anatomical connectome → hyperbolic manifold structure
3. Recurrence-free training avoids BPTT latency

---

## Immediate Next Steps

1. **Refine Option 1 prototype:** Add graph convolution input to SiLIF layer (connect GNN encoder to spiking neuron)
2. **Refine Option 2 prototype:** Implement actual second-order spike representation from paper (currently first-order only)
3. **Refine Option 3 prototype:** Connect local plasticity to actual spiking activity (currently uses self-spikes as proxy)
4. **Create hybrid prototype:** Combine Option 1 (SiLIF) + Option 2 (COS-GNN) + Option 3 (HP branches) into single unified model
5. **Test on ALS benchmarks:** Run cue-learning and graph-dependent classification tasks with merged architecture

---

## Files in `C:\Users\user\SIR program\`

```
papers/          (extracted paper content — not yet saved)
prototypes/
  option1_silif_neuron.py       — SSM-parameterized LIF neuron
  option2_cos_gnn_bridge.py     — COS-GNN PDE dual-time bridge
  option3_global_local_hp.py    — Global-Local hybrid plasticity
  option4_manifold_spiking_gnn.py — Manifold spiking GNN (DvM)
notes/
  research_plan.md              — This analysis
results/                        (empty — for experimental output)
```

All four prototypes are in `prototypes/` and all smoke-tested successfully. No files outside `C:\Users\user\SIR program\` were touched.
