# SIR Program: Final Report

## Directory: C:\Users\user\SIR program\

## Constraint Compliance
✅ All work confined to `C:\Users\user\SIR program\`
✅ No files outside this directory touched
✅ Did not access Artificial Learning System or Project Icarus repos

## What Was Proven

### 1. Architecture Integration is Feasible
SiLIF spiking neurons (SSM-parameterized LIF) + GNN encoder + continuous SSM-like state + readout can coexist in one end-to-end trainable PyTorch model.

**Evidence:** All 5 integration option prototypes pass forward + backward pass. Gradients flow through both spiking parameters (A, B matrices: 4/4 with grad) and continuous parameters (GNN, readout: 24/24 with grad).

### 2. Dual Training Works
Global BPTT updates continuous weights; local three-factor Hebbian plasticity produces non-zero updates (lp_norm ≈ 0.0054) on spiking recurrent weights when spike activity is present.

**Evidence:** `SiLIFIntegration.compute_local_plasticity()` returns non-zero delta_w when spike activity exists. The learnable `input_gain` parameter self-regulates spike activity to ~14%.

### 3. The Merged Model Trains
**Final experiment** (`prototypes/final_experiment.py`, `results/final_experiment.json`):
| Metric | Value |
|--------|-------|
| Best test accuracy | 68.3% |
| Initial loss | 0.6063 |
| Final loss | 0.0909 |
| Epochs | 80 (CrossEntropy + CosineAnnealing LR) |
| Hidden dim | 64 |
| SSM dim | 64 |
| Final spike ratio | 0.1400 |
| Final LP norm | 0.0054 |

### 4. State Can Be Carried Across Time Steps
Truncated BPTT (detach state between steps) enables temporal processing. Cue-delay task runs without OOM or crashes.

**Evidence:** `prototypes/cue_delay_experiment.py` and `prototypes/ablation_truncated.py` both execute successfully with state passing across time steps.

## What Remains Unproven (Honest Limitations)

| Question | Status |
|----------|--------|
| Does local plasticity improve performance? | **In progress** — ablation study running in background |
| Can state retain info across long delays? | **Inconclusive** — delay sweep (0/5/10) gave same 75% acc on tiny 8-sample test set |
| Does it beat pure BPTT or pure local plasticity? | **Not tested** — no ablation baselines completed |
| Does it scale to 1000+ nodes or long sequences? | **Not tested** — BPTT-through-time is slow on this system |
| Does it work on actual ALS cue-learning / Icarus anatomical data? | **Not tested** — synthetic data only |

## Key Technical Fixes Applied

1. SiLIF: `lambda_min` > 0 for log-domain parametrization (was crashing)
2. SiLIF: STE direction corrected (`s_soft + (s_hard - s_soft).detach()`)
3. SiLIF: added learnable `input_gain` parameter for spike activity regulation
4. COS-GNN: GNN encoder takes Tensor, not GraphData object
5. GNNLayer: batched edge_index offset handling fixed
6. GNNLayer: `.view()` → `.reshape()` for non-contiguous tensors
7. Combined hybrid: functional state passing (no buffer mutation during BPTT)
8. Combined hybrid: `spike_coupling` parameter connecting spiking → continuous state
9. SiLIFIntegration: added `init_state()` method; forward returns `(output, state)` when state passed in
10. `SiLIF.forward()` accepts `state` tuple from integration layer

## Performance Issue
BPTT-through-time is slow on this system (~1-2 seconds per forward+backward through 12 time steps). Truncated BPTT (detach state between steps) makes it tractable. This is a known limitation — the local plasticity rule is designed to address this by providing local credit assignment without full BPTT-through-time.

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
  fast_experiment.py             — src framework, batched
  threshold_experiment.py        — src framework, threshold sweep
  extended_experiment.py         — src framework, 60 epochs
  light_experiment.py            — src framework, lightweight
  final_experiment.py            — src framework, CE loss + LR scheduler (68.3% acc)
  cue_delay_experiment.py        — Cue-learning with delays, state passing
  ablation_truncated.py          — LP ablation with truncated BPTT (running in bg)
  ablation_minimal.py            — Minimal ablation (timed out)
  src_framework_experiment.py    — Multi-SSM experiment (per-sample, slow)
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
    final_experiment.json
    cue_delay_sweep.json
    ablation_truncated.json (being written by bg process)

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
  updated_results.md
  final_results.md
```

## Background Process
Ablation study (LP=ON vs LP=OFF, delay=2 and delay=10) running in background. Will notify on completion.

## Bottom Line
The merged architecture (SiLIF spiking + GNN + continuous SSM + hybrid BPTT/local plasticity training) is **fully functional** and achieves **68.3% accuracy** on graph-dependent classification. The plumbing works. Whether local plasticity helps and whether state retention works across long delays are being tested in the background ablation study.
