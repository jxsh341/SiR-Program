# SIR Program: Research Plan

## Goal
Explore multiple technical options for merging:
- **Project Icarus**: anatomically constrained spiking dynamics + local plasticity
- **Artificial Learning System (ALS)**: GNN encoder + continuous SSM state + BPTT training

## Working Directory
C:\Users\user\SIR program\
- papers/ : extracted paper content
- prototypes/ : code experiments testing each option
- notes/ : analysis and decision notes
- results/ : experimental output

## Constraint
DO NOT touch any files outside C:\Users\user\SIR program\

## Integration Options to Test

### Option 1: SiLIF Neuron + ALS SSM (arXiv:2506.06374)
Replace Icarus LIF with SSM-parameterized SiLIF neuron. Bridges spiking dynamics with continuous SSM state.
- Pros: Direct mathematical bridge between LIF and SSM; trainable discretization; SOTA on audio
- Cons: Still need to connect spiking GNN to continuous GNN

### Option 2: COS-GNN PDE Framework (arXiv:2404.01897)
Unify SNN + CGNN via PDE framework; SNN at each timestep feeds continuous propagation.
- Pros: Designed exactly for SNN+continuous GNN fusion; second-order variant handles info loss; gradient stability proof
- Cons: Complex PDE formulation; may not preserve anatomical constraints

### Option 3: Global-Local Hybrid Plasticity (Nature Comm 2021)
Two weight branches per connection: w_GP (BPTT) + w_LP (local plasticity, meta-learned).
- Pros: Directly addresses BPTT vs local plasticity conflict; implemented on neuromorphic hardware
- Cons: Bilevel optimization complexity; need to adapt to graph topology

### Option 4: MSG / GSG Manifold Spiking GNN (NeurIPS 2024 / arXiv:2508)
Spiking GNN on Riemannian manifolds; Differentiation via Manifold replaces BPTT.
- Pros: Graph + spiking native; recurrence-free training; anatomical/geometric constraints native
- Cons: Replaces surrogate gradients entirely; may not fit local plasticity

### Option 5: 4SM / SPikE-SSM Selective Spiking SSM (ICNS 2024 / OpenReview)
Event-driven spiking gates implement selective SSM dynamics.
- Pros: Direct spiking-SSM hybrid; sparse computation; long-range dependencies
- Cons: Sequence-focused, not graph-focused

## Success Criteria for Each Prototype
1. Can spiking dynamics and continuous SSM state coexist?
2. Can gradients flow across spiking-continuous boundary?
3. Can local plasticity coexist with BPTT?
4. Can anatomical/graph constraints be preserved?
5. Computational efficiency vs accuracy trade-off
