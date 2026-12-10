# Acceleration Engineering Evidence — Standalone Dossier

**Kind of evidence: ENGINEERING.** Nothing in this document is a finding about cognition. No value here may enter an endpoint, an analysis, or a claim about what any experiment demonstrated. That boundary is the source document's own words (`docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` line 4; `docs/sir_acceleration_tool/SIR_ICE_PERFORMANCE_CORE_PLACEMENT_2026-12-04.md` line 4).

**Purpose:** to give the acceleration work its own evidential home, as required by the three-workstream charter (`docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md`), so that it is never borrowed as scientific or commercial evidence.

**Status:** compiled from existing verified sources. **No new measurement was taken for this dossier, and no experiment was executed.**

## 1. What is proven

### 1.1 Bitwise equivalence of the compiled backend

| Claim | Measurement | Source |
|---|---|---|
| Every row of the substrate's weight matrix is bitwise identical between the SciPy reference and the compiled kernel | **40,290 of 40,290 rows**, zero differences; the mechanism is that SciPy's CSR matvec sums each row sequentially in stored index order, and the kernel preserves that order | results doc lines 20, 44; `PHASE0_PROBE_OUTPUT_2026-12-02.txt` |
| The per-spike matrix read is byte-identical and much faster | **0.2211 ms → 0.0014 ms (158.5×)**, reading 315 KiB → 43 KiB, identical on every row | results doc lines 21, 108, 285 |
| The fused whole trial is identical in spike counts, spike times and final voltage | identical, at **2.98×** (spontaneous trial, seed 11) and **9.41×** (256 stimulated targets, seed 42, 10,149 spikes) | results doc lines 23, 53–54 |
| The learning path is identical through a stateful, plasticity-coupled sequence | weight hash identical **after every trial**; final sparse matrices identical with the same **336,245 nonzeros**, compared as sparse arrays and never densified | results doc lines 24, 71, 289, 469–470 |
| The whole trial is faster in one measurement context | **13.93 s → 2.88 s** over six interleaved trials; per trial 2.32 s → 0.48 s; **4.84×** | results doc lines 87–89, 469 |

### 1.2 The full-length in-harness equivalence proof

| Element | Result | Source |
|---|---|---|
| Length | the **preregistered** length — 15 acquisition episodes per sequence, 60 sequences per split, making the split exactly `{train: 24, validation: 12, test: 24}` | proof doc line 111 |
| Verdict | all four cell types **bitwise identical**, path gate **green**, mutation **caught**, exit code 0, every cell compared in all six pairwise comparisons | proof doc line 111; ninth grant `the_precondition_that_is_now_met` |
| Path gate | each arm ran the implementation it claims — **2,295 reference / 4,095 compiled** calls on the intended paths | ninth and eighth grants; `scripts/sir_ice_in_harness_equivalence.py` |
| Mutation proof | a deliberate 1e-4 perturbation to the compiled spike threshold was **caught** (`icarus_total_spikes: 1608 vs 1606`), so the check is not vacuous | proof doc line 111; `IN_HARNESS_EQUIVALENCE.json` → `the_mutation_proof` |
| Resume integrity | the first full-length run **died silently during C2**; its C0 and C1 verdicts were loaded from their persisted files, each carrying its own path-gate call counts — recorded rather than hidden | proof doc line 111; `scripts/sir_ice_in_harness_equivalence.py` lines 1369–1378 |
| Integration | the backend was integrated into two **bound files** (`ICARUS/fly/api.py` and the hybrid's `tools/sir_acceleration/lif_compiled.py`), under separate owner grants | seventh, eighth and ninth grants → `the_compiled_backend_integration` |

### 1.3 Quiet-host, full-length cell speedups

Measured on a host running nothing else, with reference and compiled arms interleaved:

| Cell | Reference | Compiled | Ratio |
|---|---|---|---|
| C0 | 30.3 / 28.6 min | 8.3 / 8.1 min | **3.59×** |
| C1 | 27.4 / 26.1 min | 8.1 / 8.2 min | **3.28×** |
| C2 | 93.5 / 90.7 min | 26.7 / 28.8 min | **3.32×** |
| C3 | 90.5 min | 29.4 min | **3.08×** |

Source: proof doc lines 113–120; results doc line 407. **The host's own drift was 12–23× smaller than the compiled advantage on every cell** (proof doc line 122), which is what makes these ratios credible.

### 1.4 Core placement — a larger lever than the kernel

| Measurement | Value | Source |
|---|---|---|
| Whole trial, performance core vs efficiency core | **3.95×** (0.507 s vs 2.004 s) | results doc lines 321, 489; core-placement doc line 35 |
| Sparse matvec, performance core vs efficiency core | **3.08×** (0.472 ms vs 1.457 ms) | results doc lines 321, 489 |
| Spread **within** a core class | 1.13× (performance), 1.24× (efficiency) — the gap is between classes, not within them | results doc line 323 |
| Five workers pinned to the performance cores vs left to the lottery | **2.28×** aggregate gain (1.4902 → 3.4046 trials/s) | core-placement doc line 89; results doc lines 231, 356 |
| The reference's own aggregate saturation | 1.3445 → 1.4512 → 1.4902 trials/s at 3 → 4 → 5 workers: the fourth and fifth workers buy **8%** and **3%** | results doc lines 240, 355 |
| The pinned compiled path at five workers | **7.00×** aggregate | results doc line 250 |
| Pinning gains by worker count | reference 2.55× / 2.29× / 2.28× at 3 / 4 / 5 workers; compiled 2.80× / 3.05× / 3.38× | results doc line 491 |
| Processor classification | measured per logical processor with the substrate's own hot primitive on the real matrix shape (40,290 nodes, 336,245 nonzeros, 4.00 MiB), not a hard-coded model list | core-placement doc line 118 |

### 1.5 Cost model — and the distinction between measurement and derivation

| Quantity | Value | Kind | Source |
|---|---|---|---|
| Single-worker corrected cell factors | C0 **3.72×**, C1 **1.79×**, C2 **3.98×**, C3 **2.50×** | derived, composed from the measured trial ratio and the measured substrate share; stable to ≤0.2 percentage points across re-measurement | results doc lines 127, 185 |
| The composition | trial factor `0.986 / 4.84 + 0.014 = 0.2177` — the substrate's share times the measured ratio, plus the 1.4% that is not simulation | derived, with the assumption stated in the source | results doc lines 129, 131 |
| 240-unit programme, single-worker model | **192.5 h → 73.8 h (2.61×)**, ≈119 h saved | derived | results doc lines 147, 193 |
| Experimental arm / control arm split | 62.5 → 21.9 h (2.85×); 130.0 → 51.9 h (2.50×) | derived | results doc lines 191–192 |
| Remaining-scope makespan simulation | 188.4 h → 82.5 h (pinned reference) → 21.9 h (compiled and pinned) | **derived**, and the control arm's per-unit cost is **assumed** | results doc line 496 |
| The run's own median per-unit costs | **C0 113.0 min, C1 121.3 min, C2 264.7 min, C3 258.8 min** (24 units per cell, under the live run's load, with P-core pinning active for the later part) | **measured** | results doc line 426; proof doc line 426 |
| The apparent cost "drift" | the substrate's cost per call moved 1,305 ms → 3,928 ms → back to 1,305 ms — a 3.01× swing matching the 3.08× core-class ratio, therefore **not** a trend | measured, and explained | results doc lines 197, 325 |
| The ALS's share | 48.7 s per optimiser step, 39.0 min per cell; in C1 it is **37%** of the cell and is **not accelerated** | measured | results doc lines 199, 377–379 |

### 1.6 Negative results that closed options

- **The GPU backend is WITHDRAWN, not deferred.** There is no large matrix product in this workload; the simulation is event-driven and the matrix is read once per spike in small slices (results doc lines 33, 371–375).
- **The ALS is separately scoped and is not a GPU problem.** Its cost is framework overhead on a 1-node, 0-edge graph; a GPU would make it slower (results doc lines 377–379).
- **The largest single win was not the matrix multiply.** It was removing a 315 KiB dense materialisation from the per-spike path — a 7.3× traffic reduction that saturates the host's memory bus, which is why the reference's aggregate is nearly flat above three workers (results doc lines 252, 281, 285, 355).

## 2. What is NOT proven

1. **No measured end-to-end programme speedup at five concurrent workers on the live switch.** The **7.00×** is the pinned compiled path's aggregate trial throughput (results doc line 250); the **2.61×** programme figure is a single-worker cost-model composition; the makespan simulation is derived and assumes the control arm's per-unit cost. **Quote the 2.61× as a model and the 7.00× as a throughput measurement, never as one measured programme speedup.**
2. **The absolute quiet-host speeds do not transfer to concurrent operation.** The reference's aggregate is bandwidth-limited, and the fourth and fifth worker buy 8% and 3% (results doc lines 240, 355). The concurrent-worker case must be re-measured on the real switch before any programme-level number is quoted (seventh grant dossier line 130).
3. **The ALS's backward pass is untouched.** In C1 it is 37% of the cell, which is exactly why C1's factor is 1.79× while C2's is 3.98×.
4. **Equivalence is an implementation property, not a scientific one.** A bitwise-identical faster backend means the same experiment at lower cost. It says nothing about whether the experiment's design is adequate — and SiR-ICE demonstrated at first hand that a correct instrument can still measure the wrong condition.
5. **The proof ran against the harness as it stood, with the acceptance instrument's accuracy bug present.** The bug was in the measurement, not the substrate, so the equivalence verdict is unaffected; the caveat is recorded in the source (proof doc line 124).
6. **The `results/sir_ice_in_harness_equivalence/IN_HARNESS_EQUIVALENCE.json` artefact is the reduced-length run** (1 acquisition episode, 3 sequences per split). The full-length verdict is recorded in the proof document (lines 111–120), the grants, and the script's resume logic. **Do not cite the JSON as the full-length proof.**

## 3. Superseded sources and figures that must not be cited

| Superseded | Where it is superseded | Source |
|---|---|---|
| The pre-correction cell table (C0 3.74×, C1 ~4×, C2 4.04×, C3 4.04× and the 102.6/102.0/231.0/201.2 min cost base) | by the regenerated cost model: C0 3.72×, C1 1.79×, C2 3.98×, C3 2.50× | results doc lines 122–127, 185 |
| "the experimental arm 50.9 h → 12.9 h, 3.95×" | by 62.5 h → 21.9 h, 2.85× | results doc lines 141, 191 |
| The 3.202 s → 0.697 s per-trial basis and the 2.505 s per-trial saving | by the single-context 4.84× ratio carried through as `0.986/4.84 + 0.014` | results doc lines 160, 162, 481–482 |
| Any "4.0×" programme claim | by the 2.61× corrected model, with the 7.00× throughput measurement reported separately | results doc lines 199, 505 |
| The 158.5× per-spike figure as the trial's speedup | it is one path's speedup; the trial's ratio is measured end to end at 4.84× | results doc lines 168, 505–506 |
| The reduced-length equivalence artefact as the full-length proof | by the proof document's full-length section and the grants | proof doc lines 95, 111 |

## 4. The honest position, in one paragraph

**The acceleration is worth roughly the same number of hours as before, but it delivers them at about 2.6× rather than 4×, and it cannot help the C1 cells' ALS backward pass at all** (results doc line 199). **On this hybrid host the single largest lever is not the kernel but the placement of the workers**: pinning to the performance cores is worth 2.28× on its own at five workers, larger than the kernel's per-trial factor (results doc lines 348, 356). **Together, the measured facts support the engineering statement "the same experiment, bitwise, at roughly a third of the cost, with the remaining cost concentrated in the ALS and in memory bandwidth" — and they support no statement whatsoever about what the system learns.**

## 5. What NEXT-1 should take from this

1. **Pin the workers to the performance cores.** The reference path saturates the memory bus above three workers, and pinning is the measured lever (2.28× at five workers).
2. **Expect 3.1–3.6× on single-arm, quiet-host cell runs** (the measured full-length ratios) and **do not assume it under five-way concurrency** — that case is measured, not modelled, only at the trial-throughput level.
3. **Do not quote a programme-level speedup for NEXT-1 until it is measured on NEXT-1's own arm set.** NEXT-1 doubles the primary matrix to 192 units before its arms, so a regenerated cost model for the new arm set is a prerequisite, and the ALS share must be modelled per cell because C1-style cells accelerate least.
4. **Keep the equivalence proof in the loop.** If the instrument corrections F1–F6 in the NEXT-1 specification touch the substrate path, the compiled/reference equivalence must be re-proven against the corrected tree — the same discipline that the corrected `pristine_restore` repeat was held to.
