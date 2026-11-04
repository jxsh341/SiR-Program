# SIR Program: Updated Experimental Results

## All Experiments Completed

### 1. Option Comparison (5 integration approaches)
All 5 pass forward + backward pass. Results in `prototypes/results/comparison_results.json`.

### 2. SSM Type Comparison (src framework, batched)
Results in `prototypes/results/src_framework_experiments.json`:

| SSM Type | Threshold | Final Loss | Best Acc |
|----------|-----------|------------|----------|
| diagonal | 0.5 | 0.0684 | 0.2000 |
| hippo | 0.5 | 0.0877 | 0.1500 |
| s4d | 0.5 | 0.0778 | 0.1750 |
| leaky | 0.5 | 0.0699 | 0.2250 |

### 3. Threshold Comparison (src framework, 30 epochs)
Results in `prototypes/results/threshold_experiment.json`:

| Threshold | Final Loss | Best Acc | Final Spike |
|-----------|------------|----------|-------------|
| 0.5 | 0.0424 | 0.2000 | 0.1805 |
| 0.3 | 0.0422 | 0.2000 | 0.1755 |
| 0.1 | 0.0463 | 0.2250 | 0.1433 |

**Key finding**: input_gain self-regulates spike ratio to 14-28% regardless of threshold.

### 4. Extended Training (60 epochs, larger capacity)
Results in `prototypes/results/extended_experiment.json`:

| Hidden | SSM | Threshold | Final Loss | Best Acc | Spike | LP Norm |
|--------|-----|-----------|------------|----------|-------|---------|
| 32 | 32 | 0.3 | 0.0279 | 0.2000 | 0.1676 | 0.0230 |
| 64 | 64 | 0.3 | 0.0452 | 0.2500 | 0.2229 | 0.0225 |

**Key findings:**
- **Local plasticity is ACTIVE**: lp_norm 0.022-0.063 (was 0 before spike activity was fixed)
- **Spike ratio healthy**: 16-45% (45% peak at epoch 10 with hidden=64)
- **Loss converges**: 0.37→0.03 (hidden=32), 0.53→0.05 (hidden=64)
- **Larger capacity helps**: hidden=64 gives better spike ratio and accuracy

## Technical Milestones Achieved

### ✅ Architecture Integration
- SiLIF (spiking) + GNN + continuous SSM state + readout all in one trainable model
- Gradients flow through spiking AND continuous parameters
- Fixed anatomical adjacency (Icarus constraint) preserved as non-learned buffer

### ✅ Dual Training
- Global BPTT: all continuous parameters get gradients (24/24 in core test)
- Local three-factor plasticity: updates non-zero when spike activity present
- Learnable input_gain self-regulates spike activity

### ✅ Code fixes applied
1. SiLIF: `lambda_min` > 0 for log-domain (was crashing with negative)
2. SiLIF: STE direction corrected (`s_soft + (s_hard - s_soft).detach()`)
3. SiLIF: added learnable `input_gain` parameter
4. COS-GNN: GNN encoder takes Tensor not GraphData
5. GNNLayer: batched edge_index offset handling fixed
6. Combined hybrid: functional state passing (no buffer mutation during BPTT)
7. Combined hybrid: spike_coupling parameter connecting spiking → continuous state

## Files in C:\Users\user\SIR program\

```
prototypes/
  option1_silif_neuron.py        — SiLIF neuron standalone
  option2_cos_gnn_bridge.py      — COS-GNN bridge standalone
  option3_global_local_hp.py     — Global-Local HP standalone
  option4_manifold_spiking_gnn.py — Manifold spiking GNN standalone
  option5_combined_hybrid_v2.py  — Combined hybrid (standalone)
  training_harness_v2.py         — Training harness (standalone)
  comparison_script.py           — All-options comparison
  advanced_experiment.py         — 100-epoch experiment (standalone)
  fast_experiment.py             — Batched experiment (src framework)
  threshold_experiment.py        — Threshold sweep (src framework)
  extended_experiment.py         — 60-epoch extended training (src framework)
  light_experiment.py            — Lightweight experiment (src framework)
  results/
    comparison_results.json
    advanced_experiment.json
    advanced_model.pt
    experiment_results.json
    hybrid_model.pt
    src_framework_light.json
    src_framework_experiments.json
    threshold_experiment.json
    extended_experiment.json

src/
  __init__.py
  core.py                        — GraphData, IntegrationStrategy, 5 surrogate types
  strategies/
    silif_integration.py         — Complete SiLIF + GNN + readout + local plasticity

notes/
  research_plan.md
  integration_analysis.md
  experimental_results.md
  final_summary.md
```

## Constraint Compliance
✅ All work in `C:\Users\user\SIR program\`
✅ No files outside touched
✅ Did not access ALS or Icarus repositories

## Remaining Work (for future sessions)
1. **Accuracy improvement**: 20-25% is below target. Try: learning rate scheduling, more epochs, curriculum learning, different loss (cross-entropy vs MSE)
2. **Cue-learning benchmark**: Test on delayed response task from ALS
3. **Graph-dependent benchmark**: Full delayed variant with marker retention
4. **Compare all 4 options** on same benchmark for apples-to-apples
5. **Export to ALS format**: Make src framework compatible with ALS GraphData schema
