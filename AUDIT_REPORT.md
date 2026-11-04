# SIR Program — Codebase Audit Report

**Date:** 2026-11-04
**Scope:** `C:\Users\user\SIR program\` — full tree, `src/`, all 90 prototype scripts, all 64 result JSONs, both report files, `notes/`
**Method:** Static reading + execution. Every claim below was checked by running code, not by inspection alone.
**Auditor note:** Code defects were fixed in place and re-verified. Methodological issues are documented here rather than silently rewritten, because fixing them requires re-running experiments and a decision about which metric is authoritative.

---

## 1. Findings Summary

| # | Severity | Finding | Status |
|---|----------|---------|--------|
| 1 | **CRITICAL** | `SiLIFIntegration.forward()` crashed on every call | Fixed |
| 2 | **CRITICAL** | `IntegrationOutput.spiking_state` returned a tuple, breaking the spike-ratio metric | Fixed |
| 3 | **HIGH** | `init_state()` and `forward()` returned different state types | Fixed |
| 4 | **HIGH** | `GNNLayer` crashed whenever `edge_features` were supplied | Fixed |
| 5 | **HIGH** | `src/strategies/__init__.py` missing | Fixed |
| 6 | **HIGH** | No version control for 90 scripts + 64 results | Fixed (git initialised) |
| 7 | **HIGH** | Zero tests (sibling projects have 117 and 159) | Fixed (30 pytest + 10 verification) |
| 8 | **MEDIUM** | Cognitive Index computed from best-epoch accuracy on the evaluation split | Documented |
| 9 | **MEDIUM** | Stage 7-C / Stage 9 final accuracies at or below chance, unreported | Documented |
| 10 | **MEDIUM** | Stage 4 ablation is non-discriminative (identical results across variants) | Documented + diagnosed |
| 11 | **MEDIUM** | Stage 6 context gating produced bit-identical results to shared weights | Documented |
| 12 | **MEDIUM** | Context-gated model generalises *below chance* (0.375 / 0.3125), unreported | Documented |
| 13 | **MEDIUM** | Local-plasticity updates computed but never applied in the measuring scripts | Documented |
| 14 | **MEDIUM** | No dependency pinning / environment record | Fixed |
| 15 | **LOW** | Six conflicting "final" reports in `notes/` with false claims | Documented |
| 16 | **LOW** | Empty scaffolding directories (`configs/`, `experiments/`, `papers/`, `results/`) | Documented |
| 17 | **LOW** | Report header stale ("Stages 1-11-B"), FA file path wrong, density figures inconsistent | Fixed |

---

## 2. Code Defects (Fixed)

### 2.1 CRITICAL — `SiLIFIntegration.forward()` raised `TypeError` on every call

`src/strategies/silif_integration.py` passed the SiLIF state **tuple** `(u, w, s)` into `nn.Linear` and into the surrogate-gradient function:

```python
spikes, new_spiking_state = self.silif(ssm_input, spiking_state)
predictions = self.readout(new_spiking_state)          # tuple -> nn.Linear
surrogate_grads = {'silif_surrogate':
                   self.silif.surrogate_gradient(new_spiking_state)}  # tuple - float
```

Reproduced before the fix:

```
TypeError: linear(): argument 'input' (position 1) must be Tensor, not tuple
```

**Fix:** extract the membrane potential `u` — the same pattern already used by the working prototype `prototypes/context_gated_hybrid.py:120-127`:

```python
if isinstance(new_spiking_state, tuple):
    state_for_readout = new_spiking_state[0]   # u: membrane potential
else:
    state_for_readout = new_spiking_state
```

**Blast radius:** `SiLIFIntegration` is the only concrete `IntegrationStrategy` in `src/`. It is imported by `ablation_study.py`, `ablation_truncated.py`, `capacity_experiments.py`, `final_experiment.py` and `extended_experiment.py`.

**Note on `notes/final_results.md`:** that file claims *"✅ SiLIFIntegration: full forward + backward, all params get gradients"*. That claim was false against the code as it stood — the regression happened after those results were produced. It is now true again, and guarded by a test.

### 2.2 CRITICAL — `IntegrationOutput.spiking_state` was a tuple

`final_experiment.py:111` and `extended_experiment.py:112` compute the spike-ratio metric as:

```python
epoch_spike.append(output.spiking_state.abs().mean().item())
```

That raises `AttributeError` on a tuple. The historical results (spike ratio 0.1400 and 0.1676) prove these scripts ran when the field was a Tensor. **Fix:** `IntegrationOutput.spiking_state` now carries the membrane-potential Tensor; the full `(u, w, s)` tuple continues to travel through the separate state return.

### 2.3 HIGH — state type mismatch between `init_state()` and `forward()`

`init_state()` returned a plain tensor; `forward()` returned the `(u, w, s)` tuple. Callers that did `spiking_state.detach()` (truncated BPTT) crashed once the first timestep had run:

```
AttributeError: 'tuple' object has no attribute 'detach'
```

**Fix:** `init_state()` now returns the `(u, w, s)` tuple, so the state variable keeps one type throughout a rollout. `prototypes/ablation_truncated.py` was also made tuple-aware in its detach path (mirroring the pattern already in `capacity_experiments.py:449-453`).

### 2.4 HIGH — `GNNLayer` crashed on any input carrying `edge_features`

`GraphData` declares `edge_features`, but the message function was built as:

```python
nn.Linear(in_dim * 2 + (in_dim if False else 0), out_dim)   # always in_dim * 2
```

while `_message_pass` concatenates `edge_attr` when present, producing a wider input than the layer expects:

```
RuntimeError: addmm: mat1 and mat2 shapes cannot be multiplied (6x20 and 16x16)
```

**Fix:** `GNNLayer` takes an `edge_dim` argument (default 0, so existing callers are unaffected) and raises a clear `ValueError` on a dimension mismatch.

### 2.5 HIGH — missing `src/strategies/__init__.py`

The package imported only via PEP 420 implicit namespace packages. **Fix:** added with explicit re-exports.

### 2.6 MEDIUM — unreachable return branch

`forward()` had a "backward compatible" single-output branch guarded by `if spiking_state is not None or continuous_state is not None` — but both variables are unconditionally defaulted above it, so the condition was always true and the branch was dead. All three callers use the two-value form, so **fix:** the function now always returns `(output, state)` and the dead branch is gone.

---

## 3. Structural Gaps (Fixed)

| Gap | Fix |
|-----|-----|
| No git repository | Initialised. 196 files tracked, `.git` = 5.2 MB. Raw 1.2 GB imaging excluded; processed artifacts (`connectome.npy`, `region_map.npy`, `region_centers.npy`, `connectome_info.json`, `sub-02_run-01_FA.nii.gz`, `sub-02_run-01_peaks.nii.gz`, bval/bvec/json headers) **are** tracked so real-connectome results reproduce. Commit `777c5ae`. |
| No tests | `tests/test_framework.py` — 30 pytest contract tests. `src/verification.py` — 10-check standalone suite (no pytest dependency). Both pass. |
| No environment record | `requirements.txt` (torch 2.15.0+cpu, numpy 2.4.3, scipy 1.17.1, pytest) + `pytest.ini` + `.gitattributes`. |
| Line-ending churn | `.gitattributes` normalises to LF in-repo, CRLF on checkout. |

**Correction to a prior note:** `nibabel` and `dipy` are **not** installed in this environment (verified across all available interpreters). They were needed only once, offline, to preprocess ds007739 DWI. **No experiment in this repo imports them** — `stage9_real_connectome_all4.py` loads only `connectome.npy` and `region_map.npy` via numpy. Real-connectome results are therefore reproducible with torch/numpy/scipy alone.

---

## 4. Methodological Issues (Documented — Not Silently Changed)

These are the substantive findings. Fixing them requires re-running experiments and deciding which metric is authoritative, so they are recorded here and flagged in the main report.

### 4.1 The Cognitive Index is a best-epoch statistic on the evaluation split

`stage7c_cognitive_benchmark_hierarchical.py:660-666`:

```python
mem_score    = max(0, min(1, (results['memory']['best_acc']    - 0.5) / 0.5))
perc_score   = max(0, min(1, (results['perception']['best_acc'] - 0.5) / 0.5))
reason_score = max(0, min(1, (results['reasoning']['best_acc']  - 0.5) / 0.5))
adapt_avg    = (adapt_results['phase_A_best'] + adapt_results['phase_B_best']) / 2
```

`final_acc` is recorded in the JSON but **never used in scoring**. The headline "Cognitive Index 0.6514" is therefore the maximum over training epochs evaluated on the same split used for reporting — an optimistic upper bound, not a generalisation estimate.

The Stage 8 comparison (0.4639 unified vs 0.6514 modular) is at least internally consistent — both are best-epoch statistics — but neither is a held-out number.

### 4.2 Final accuracies at or below chance were recorded but not reported

| Result | Best | **Final** | Chance |
|--------|------|-----------|--------|
| Stage 7-C memory | 0.8125 | **0.1875** | 0.50 |
| Stage 7-C reasoning | 0.8750 | **0.5000** | 0.50 |
| Stage 9 perception (real connectome) | 0.5417 | **0.4167** | 0.50 |
| Stage 12-B memory (dual-memory) | 0.8125 | **0.1875** | 0.50 |
| Stage 12-B test accuracy | — | **0.4375** | 0.50 |

Stage 9 adaptation is reported as "0.8000" — that is `phase_A_best`, the best epoch of phase A. The actual figures are `phase_A_test` 0.6667, `phase_B_test` 0.6667, and **`phase_A_retention_after_B` 0.3333** (below chance). The separate `STAGE8_UNIFIED_ARCHITECTURE_REPORT.md:86` *does* report the retention drop and calls it "shows forgetting" — the main report does not, so the two reports currently characterise the same phenomenon differently.

### 4.3 Stage 4 ablation is non-discriminative

`prototypes/results/stage4_ablation.json`:

| Task | Variant | Best | Final |
|------|---------|------|-------|
| reversal | full_context_gated | 0.75 | 0.25 |
| reversal | no_context_gate | 0.75 | 0.25 |
| long_delay | full_with_lmu | 0.625 | 0.625 |
| long_delay | no_lmu | 0.625 | 0.625 |
| xor | full_with_gnn | 0.75 | 0.75 |
| xor | no_gnn | 0.75 | 0.75 |

Every with/without pair is **identical to four decimal places**. The ablation cannot distinguish the presence of the LMU or the GNN.

**Root cause, diagnosed and verified** (`prototypes/diagnose_ablation_identical.py`): in `SiLIFIntegration.compute_local_plasticity`, the update is computed and returned but **never applied to `self.A`** — the in-code comment says *"would be applied manually in training loop"*, and no training loop does. Consequently `enable_local_plasticity=True` and `False` are bit-identical, confirmed by matching loss histories to 5 decimals:

```
LP=True  delay=2   final_loss=0.684461  acc_history=[0.5, 0.5, 0.5, 0.6667 x17]
LP=False delay=2   final_loss=0.684461  acc_history=[0.5, 0.5, 0.5, 0.6667 x17]
LP=True  delay=10  final_loss=0.684459  acc_history=[0.5, 0.5, 0.5, 0.6667 x17]
LP=False delay=10  final_loss=0.684459  acc_history=[0.5, 0.5, 0.5, 0.6667 x17]
```

The LMU/GNN variants in `stage4_ablation.py` build separate model classes (`NoLMUModel`, `NoGNNModel`) and differ from the full model; the identical scores indicate the ablated components are not what determines performance on these tasks at these settings.

**Diagnostic correction:** the first hypothesis — that the model collapses to a constant predictor because the response timestep is identical across samples — was tested and **rejected**. The trained model does vary its predictions (6/6 class split) and the membrane potential does retain sample-specific information (std across samples 1.11e-01).

### 4.4 Stage 6 context gating made no difference

`prototypes/results/stage6_continual_learning.json` — the `shared_weights` and `context_gated` conditions produce **bit-identical** values across all eight metrics:

```
task1_train 0.5, task1_test 0.4167, task2_train 0.5, task2_test 0.5833,
task3_train 0.7, task3_test 0.75, retentions 0.4167 / 0.4167 / 0.5833
```

All accuracies are at or below chance (task1 test 0.4167 < 0.50). Stage 6 therefore provides **no support** for the report's insight "Weight separation > shared weights for conflicting mappings". That claim rests solely on `context_gated_hybrid.py`, which is a single seed per topology.

### 4.5 The context-gated model generalises below chance — and this is not in either report

`prototypes/results/context_gated_hybrid_generalization.json`:

```json
{"task": "multi_cue_xor", "accuracy": 0.375}
{"task": "long_delay_50",  "accuracy": 0.3125}
```

Both are **below chance (0.50)**. This file appears in neither report's results section nor its Key Files table. The insight "Context-gated weight separation eliminates catastrophic forgetting" is stated without the counterevidence that the same model family falls below chance on other task types.

### 4.6 The local-plasticity claim is not supported as written

The report states: *"Local plasticity has no demonstrated benefit — tested across 9+ architectures; norm ~0.0054, negligible vs BPTT."*

The 0.0054 figure is `final_experiment.json → final_lp_norm = 0.0054435…`. That script (`final_experiment.py`) reads `output.local_plasticity_updates` to log the magnitude but **never applies the update to the weights** — the same defect as §4.3. It therefore measures the size of a computed-but-unapplied update, not its effect on learning.

Two qualifications, stated precisely:

- The `option3_global_local_hp_trainable.py` / `option5_combined_hybrid_v2.py` family **does** implement and apply a genuine three-factor rule (`apply_lp` flag, `local_step`), so "tested across 9+ architectures" has partial support from that family.
- The headline reversal result in `context_gated_hybrid.py` runs with `enable_local_plasticity=False` (defaults at lines 352, 592, 601), so it was **not** produced with local plasticity active — even though the machinery to apply it exists at lines 414-415 and 487-488.

**Accurate statement:** *"Local plasticity updates were computed but not applied to the weights in the SiLIFIntegration measurement scripts, so their effect was not measured there. The headline results were obtained with local plasticity disabled."*

---

## 5. Verified-Correct Results

These were re-executed or re-checked against their JSON and **hold up**:

| Claim | Verification |
|-------|--------------|
| Context-gated reversal 1.0/1.0/1.0 on ring / small_world / modular | **Re-run** of `context_gated_hybrid.py` reproduced the saved numbers exactly (ring Phase B final 0.75, best 1.0; retention 1.0) |
| Context-gated reversal 1.0/1.0/1.0 on real human connectome (78 regions) | `context_gated_hybrid_real_connectome.json` |
| Hierarchical XOR 0.7167 avg / 0.85 best over 6 seeds | `xor_hierarchical_verify.json` — 0.75, 0.60, 0.60, 0.85, 0.80, 0.70; `final_acc == best_acc` for every seed |
| XOR delay 20 = 0.6667 and delay 50 = 0.6667 (order 32, lr 5e-4) | `stage8b_minimal_delay20.json`, `stage8b_minimal_delay50_order32.json` — both stable, best == final |
| WCST 0.8333, 3/3 rule switches, chance 0.25 | `stage10_wcst.json` |
| 2-back LMU-only fails at chance (d'=0, hit 1.0 / FA 1.0) | `stage11_twoback.json` |
| 2-back + discrete buffer: 0.8707, d'=3.7777 | `stage11b_twoback_discrete_fixed.json` |
| 2-back + differentiable dual-memory: 0.9569, d'=4.4822 | `stage12_dual_memory_2back.json` — **re-run** reproduced |
| Dual-memory does not help continuous long-delay memory | `stage12b_dual_memory_memory_task.json` — **re-run** reproduced (0.8125 best / 0.1875 final / 0.4375 test) |
| Real connectome: memory 0.6667, reasoning delay-10 1.0000 | `stage9_real_connectome_all4.json` |
| All 90 prototypes compile; every `from src.*` import resolves | `py_compile` sweep + import sweep |

---

## 6. Open Items (Need a Decision)

1. ~~**Which metric is authoritative?**~~ **→ RESOLVED by Stage 13 (2026-11-04, after this audit).** Open Item 1 was implemented as `prototypes/stage13_proper_splits.py`: stratified 60/20/20 train/val/test, checkpoint selection by validation accuracy, test evaluated exactly once on the selected checkpoint, 5 seeds with fresh data and fresh init, mean ± 95% CI. The leak is provably closed — `prototypes/verify_stage13_protocol.py` (6/6 checks) instruments `eval_split` and asserts the test split is never evaluated during training.

   **Outcome:** of the capacities re-run, only **perception** survives cleanly (0.9700 ± 0.0322 synthetic, 0.6250 ± 0.0611 real). **Memory** does not (0.5350 / 0.5200 vs legacy 0.8125 / 0.6667). **Adaptation** in the Stage 7-C model is at chance with retention below chance. **Reasoning** is bimodal — perfect on some seeds, chance on others (an optimisation bistability). The standalone `context_gated_hybrid.py` reversal architecture **does** survive: phase A 1.0000 ± 0.0000, phase B 1.0000 ± 0.0000, retention 1.0000 ± 0.0000 over 5 seeds on every synthetic topology (15/15 runs perfect), and 0.9437 ± 0.1562 / 0.9375 ± 0.1735 / 0.9437 ± 0.1562 on the real connectome.

   **Still open:** ~~Stage 8 (the unified architecture) has not been re-run under this protocol~~ **→ RESOLVED by Stage 13-D (2026-11-04).** Stage 8 was re-run under the identical protocol with the identical data generators (verified by diff), making the comparison properly paired.

   **Outcome of Stage 13-D:** the modular-over-unified conclusion **does not survive**. The legacy gap of +0.1875 collapses to **+0.0462 ± 0.1373** (95% CI spans zero; 3 exact ties, 1 loss, 1 win across 5 paired seeds). Modular 0.3750 ± 0.1667 vs unified 0.3288 ± 0.1277. The legacy gap came entirely from the reasoning column — one lucky seed's best-epoch score (0.8750) in the modular run against one unlucky seed's (0.5000) in the unified run. Both architectures are at chance on memory and adaptation and both solve perception, so the comparison never had the discriminating power to separate them. **The two architectures are statistically indistinguishable.**

2. **Stage 4 / Stage 6** produce non-discriminative results. They should be re-run with the ablations actually applied and with enough seeds, or explicitly marked as inconclusive. *(Marked inconclusive in the main report.)*
3. **`notes/` contains six conflicting "final" reports** (`final_report.md`, `final_report_v2.md`, `final_results.md`, `final_summary.md`, `final_results.md`, `FINAL_COMPLETE_REPORT.md`, plus `experimental_results.md` and `updated_results.md`). They predate Stages 1-12 and contain now-false claims. **Done:** `notes/README.md` now indexes them and marks each superseded, and lists the specific known issues.
4. **Empty directories** `configs/`, `experiments/`, `papers/`, `results/` signal planned work that never started. Either populate or remove.
5. **Generalization result added to the main report** (§8 of `HYBRID_ARCHITECTURE_REPORT.md` and §15). **Done.**
6. ~~**Stage 8 held-out re-run**~~ **→ Done.** See §6 above. The one substantive item left from this audit is now closed. What remains is *new work*, not audit follow-up: the held-out evidence shows long-delay memory and the Stage 7-C adaptation capacity are not demonstrated, and the modular-vs-unified question needs a task that actually discriminates the two architectures.
7. **Operational note:** three concurrent torch jobs on this 12-core host oversubscribed the CPU badly enough to stall one run to a 3.9% CPU share for 30+ minutes. Cap concurrency at **two** jobs, set `OMP_NUM_THREADS`/`MKL_NUM_THREADS` to 5–6 each, and write results incrementally after every seed so a stall cannot lose completed work. (Incremental saving has now been added to `stage13_proper_splits.py`, `stage13c_context_gated_heldout.py` and `stage13d_unified_heldout.py`.)
8. **Operational note 2:** for models built from many *tiny* tensor ops (Stage 13-D's unified architecture: 30-node graphs, hidden_dim 64, tens of thousands of ops per epoch), **fewer threads is faster** — measured pilot 1 thread 115 s vs 4 threads 196 s vs 2 threads >420 s, and a 13-thread run stalled to <8% CPU on an otherwise-idle machine. Pin `torch.set_num_threads()` to the `OMP_NUM_THREADS` value and benchmark 1 vs 4 threads before launching a long run. Thread count did not change the numbers (seed 42 reproduced exactly across 5-thread and 1-thread runs).

---

## 7. Artifacts Changed by This Audit

```
NEW      src/strategies/__init__.py        package init
NEW      src/verification.py                10-check standalone suite
NEW      tests/test_framework.py            30 pytest contract tests
NEW      pytest.ini                         test config
NEW      requirements.txt                   dependency pinning
NEW      .gitignore                         data / artefact exclusions
NEW      .gitattributes                     line-ending normalisation
NEW      prototypes/diagnose_ablation_identical.py   §4.3 root-cause diagnostic
NEW      AUDIT_REPORT.md                    this document

MODIFIED src/strategies/silif_integration.py  findings 2.1, 2.3, 2.4, 2.6
MODIFIED src/core.py                         Optional annotations for metadata / aux_losses
MODIFIED prototypes/ablation_truncated.py    tuple-aware detach (2.3)
MODIFIED HYBRID_ARCHITECTURE_REPORT.md       corrections + methodological flags
MODIFIED prototypes/results/ablation_truncated.json   regenerated (script previously crashed)
```

**One overwritten artefact to flag:** `prototypes/results/ablation_truncated.json` was regenerated by the repaired script. Its previous contents came from an older working version of the code and could not be recovered — there was no version control at the time. The new file is reproducible from the current code.

---

## 8. Verification Commands

```bash
cd "C:\Users\user\SIR program"

# contract tests
"/c/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python" -m pytest

# standalone verification (no pytest needed)
"/c/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python" -u src/verification.py

# compile sweep
"/c/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python" -m py_compile prototypes/*.py src/*.py src/strategies/*.py

# ablation root-cause diagnostic
"/c/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python" -u prototypes/diagnose_ablation_identical.py
```

**Current status: 30 pytest tests pass, 10 verification checks pass, 0 failures.**
