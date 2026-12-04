# THE REGENERATED COST MODEL: WHAT THE LIVE RUN'S MEASUREMENTS ACTUALLY SAY

**Date:** 2026-12-03
**The kind of evidence this is:** ENGINEERING EVIDENCE. Nothing here is a finding about cognition.
**The artefact:** `results/sir_ice_cost_model/COST_MODEL_REGENERATED.json`, produced by `tools/sir_acceleration/regenerate_cost_model.py`.
**The scope:** the 62 cell-runs that have completed in the live execution.

---

## 1. WHY THIS DOCUMENT EXISTS

`prototypes/sir_ice_cost_model.py` is a **bound file** — its digest is in the execution seal — so it cannot be changed while the execution is live. This document therefore **regenerates** the model rather than editing it, from the telemetry of the units that have actually run.

The bound model's inputs were measured on **2026-11-26**, on a host with **2.5 GiB available** out of 15.7 GiB. The run is now executing on a host in a different state. **Every input has been replaced by a measurement from the live execution.**

---

## 2. THE SUMMATION RULE — VALIDATED, NOT ASSUMED

The telemetry's stages **nest**: `acquisition` contains `substrate_trial`, `substrate_acquisition` and `als_backward`. Summing every stage counts the same seconds more than once — the milestone's own file over-counts by **1.54× to 2.06×**.

**The rule here sums only the top-level stages:**

```
acquisition + probe + checkpoint_restore + checkpoint_serialise
            + coordination + gap + input_preparation + storage + verification
```

**THE VALIDATION:** applied to the milestone's own first four units, this rule reproduces its per-cell figures **exactly** — C0 102.6, C1 102.1, C2 231.0, C3 201.2 minutes. The rule is not a plausible assumption; it is checked against the figures it is replacing.

**A defect this caught in my own first attempt:** the initial version of this model omitted `probe` and `als_backward`, which understated C3 by **38 minutes per cell** and reported the simulation's share as 30% rather than 77%. The mistake was caught by testing the rule against the milestone's figures, which is why the validation is part of the model rather than a note in the document.

---

## 3. THE MEASURED PER-CELL PROFILE

From the 62 completed units:

| the cell | n | the cell cost (min) | the mean | the stdev | **the RECENT window** | **the recent vs the mean** |
|---|---|---|---|---|---|---|
| **C0** (neither learns) | 18 | 46 – 172 | 116.2 | 32.2 | **150.7** | **+30%** |
| **C1** (the ALS learns) | 18 | 46 – 171 | 115.2 | 32.4 | **146.2** | **+27%** |
| **C2** (the Icarus learns) | 17 | 114 – 407 | 278.8 | 82.0 | **341.8** | **+23%** |
| **C3** (both learn) | 16 | 111 – 405 | 270.9 | 80.5 | **333.0** | **+23%** |

**The "RECENT" column is the 3 most recently completed units of that type. It is the better predictor of the remaining work.** The last column is the difference between the recent window and the run's mean — **it is arithmetic, not a trend**: the series oscillates over a 4× range because of the host's core lottery (§5), so the column measures the window's position in an oscillation, not a continuing rise. **See §5, which supersedes this document's earlier reading of that column as a drift.**

---

## 4. THE SUBSTRATE'S SHARE — THE NUMBER THE ACCELERATION ACTUALLY DEPENDS ON

This is the measured decomposition of each cell, and it is the figure that decides what the acceleration can and cannot buy:

| the cell | **the substrate's share** | the ALS's backward share | the peak RSS |
|---|---|---|---|
| **C0** | **93.5%** | 0.0% | 344 MiB |
| **C1** | **56.4%** | **37.0%** | 375 MiB |
| **C2** | **95.7%** | 0.0% | 404 MiB |
| **C3** | **76.8%** | **18.9%** | 434 MiB |

**A correction to the acceleration document's cell-level figures, and it matters.** The results document derives the cell-level speedups from the trial's 4.84× applied to the *acquisition* stage. **That overstates the gain in the two cells where the ALS learns**, because the ALS's backward pass is **inside** the acquisition and the compiled backend does not touch it:

| the cell | the acceleration document's factor | **the corrected factor** (the substrate's share only) |
|---|---|---|
| C0 | 3.75× | **3.71×** (essentially unchanged) |
| C1 | 3.80× | **1.78×** |
| C2 | 4.04× | **3.97×** |
| C3 | 4.04× | **2.50×** |

**The derivation:** the substrate's time is multiplied by the trial's compiled factor (`0.986/4.84 + 0.014 = 0.2177`) and everything else is unchanged. C1: `0.562 × 0.2177 + 0.438 = 0.5604` → **1.78×**.

**The C1 correction is the large one.** C1's cell is 56% substrate and 37% ALS backward, so accelerating the substrate can only touch the 56%. **The ALS's backward pass is a separate research problem** (§6.2 of the acceleration document) and is not solvable by the compiled backend.

**The programme-level consequence, computed on the live run's measured cell costs:**

| the scope | at five workers, now | with the compiled backend | the ratio |
|---|---|---|---|
| the experimental arm (96 units) | 60.8 h | **21.4 h** | 2.85× |
| the control arm (144 units, C3-based) | 128.8 h | **51.4 h** | 2.50× |
| **the whole 240-unit programme** | **189.7 h** | **72.8 h** | **2.61×** |

**So the correction moves the programme's ratio from 4.01× down to 2.61× — but the absolute saving barely moves: 116.9 h against the 110.7 h the acceleration document claims.** The reason is that the measured cell costs are ~19% higher than the milestone's (the drift in §5), which inflates the "now" column by about as much as the ALS correction reduces the gain.

**The honest statement of the position: the acceleration is worth roughly the same number of hours as claimed, but it delivers them at 2.6× rather than 4.0×, and it cannot help the C1 cells' ALS backward pass at all.**

**This is a measurement, not an argument:** the substrate's share is computed from the telemetry, with the plasticity-armed acquisition taken from the instrumented stage where it exists (14 of 15 C2 units, 14 of 15 C3 units) and from the acquisition's remainder where it does not.

---

## 5. THE COST "DRIFT" — CORRECTED: IT IS AN OSCILLATION, AND THE MECHANISM IS MEASURED

> **CORRECTED 2026-12-04. THE SUPERSEDED CLAIM IN THIS SECTION WAS: "THE DRIFT IS CONTINUING, NOT LEVELING OFF... This is a live, measurable trend and the projection is the thing to watch." THAT WAS WRONG, AND IT WAS WRONG IN A WAY THAT WOULD HAVE MISLED EVERY PROJECTION BUILT ON IT.** The measurement that overturned it, and the corrected reading, are below. **The per-cell cost figures, the means, the stdevs and the recent-window values in §3 are UNCHANGED and remain correct — they are measurements. What is superseded is the INTERPRETATION of the difference between the recent window and the run's mean as a continuing upward trend.**

**THE ARITHMETIC, WHICH WAS CORRECT AND IS STILL CORRECT.** Comparing the first three completed units of each type against the last three:

| the cell | the first 3 | the last 3 | the difference |
|---|---|---|---|
| C0 | 102.4 min | 150.7 min | **+47.2%** |
| C1 | 103.4 min | 146.2 min | **+41.4%** |
| C2 | 256.4 min | 341.8 min | **+33.3%** |
| C3 | 241.7 min | 333.0 min | **+37.8%** |

**THE SERIES IS NOT MONOTONIC, AND THAT IS THE WHOLE FINDING.** The substrate's cost per call over the run moved **1,305 ms → 3,928 ms → and back down to 1,305 ms**. The run was **twice as fast at hour 31 as at hour 88**. **A series that goes up and then comes back down cannot be a drift, and a projection built on its endpoint projects the host, not the workload.**

**THE MECHANISM, MEASURED: THIS HOST IS A HYBRID CPU, AND THE CORE A WORKER LANDS ON IS WORTH 3.95×.** The host is a **12th Gen Intel Core i5-12450HX — 4 performance cores + 4 efficiency cores, presented as 12 logical processors.** The substrate's **whole reference trial**, pinned one logical processor at a time:

| the core class | the logical processors | the whole reference trial | the SpMV alone |
|---|---|---|---|
| the performance cores | 0–7 | **0.507 s** | **0.472 ms** |
| the efficiency cores | 8–11 | **2.004 s** | **1.457 ms** |
| **the ratio** | | **3.95×** | **3.08×** |

**The observed 3.01× swing in the cost per call matches the 3.08× core-class ratio.** With five workers unpinned on twelve logical processors, the placement is a lottery per unit — and that is what produces a bimodal, non-monotonic spread.

**THE ALTERNATIVE EXPLANATIONS WERE MEASURED AND ELIMINATED, NOT ASSUMED AWAY:**

| the candidate | the test | the result |
|---|---|---|
| a memory leak | the peak RSS per unit | **constant**, 343–434 MiB — eliminated |
| more work | the trial counts | **constant**, 1,800 / 1,080 — eliminated |
| CPU throttling | `% Processor Performance` per logical processor | **151–172%** of base on all twelve — turboing, not throttling — eliminated |
| allocation churn | the workers' minor-fault rate, live | **0 faults/s** — eliminated |
| **the worker count** | a regression of log(per-call wall) on cell type, concurrency and a smooth time trend, over all 71 units | the concurrency coefficient is **1.035× per worker** (3 → 5 workers = **1.07×**) — **too small to explain a 3× swing** |
| the memory bus | the streaming bandwidth under the live load vs a quiet host | **4.4 GB/s vs 15.8 GB/s** — saturated, and a real multiplier |
| **the core class** | the per-core trial time, pinned | **3.95×** — the dominant term |

**THE SUPERSEDED CAUSE, NAMED.** This section previously attributed the rise to the worker count: *"the run is now at five concurrent workers, and the per-cell cost is dominated by the bandwidth-bound simulation."* **The worker count is the smallest of the effects measured (1.07× for 3 → 5), not the largest (3.95×).**

**THE CONSEQUENCES, REVISED:**

1. **The recent window remains the right basis for the projection — but for a different reason.** It is not because a trend is continuing; it is because **the recent window is more likely to reflect the units still in flight**, and the honest statement is that the per-unit cost is **host-determined over a 4× range**, so any single-window projection carries that uncertainty.
2. **The milestone's figures (C0 102.6, C2 231.0, C3 201.2) remain the validated basis for the summation rule, and are still not representative of the current host state** — but for a measured reason: the core lottery, not a trend.
3. **The projection in §6 should be read as a projection onto a HOST STATE, not a workload.** The measured way to remove that uncertainty is to pin the workers to the performance cores, which is worth **2.28×** on the reference path and is **byte-for-byte output-neutral** (the same seeds on a performance core and an efficiency core produce identical final-voltage hashes, spike counts and weight hashes, for both backends).

**THE SOURCE OF THE CORRECTION:** `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_RESULTS_AND_EFFICIENCY.md` §5.7, which carries the per-core measurements, the elimination table and the byte-identity safety test.

---

## 6. THE PROJECTION TO THE END

**171 units remain: 6 C0, 6 C1, 7 C2, and 152 C3 (which includes the 144 control units).**

| the workers | the effective workers | on the run's mean | **on the recent window** |
|---|---|---|---|
| 3 | 2.55 | 291 h | **358 h** |
| 4 | 3.40 | 218 h | **269 h** |
| **5 (current)** | **4.25** | **175 h** | **215 h** |
| 6 | 5.10 | 146 h | **179 h** |

**At the current five workers, the recent-window projection is ~215 hours.** The parallel-efficiency allowance of 15% is the bound model's own, applied to the measured mean cell cost.

**Three honest conditions on that number:**

1. **It is a projection from the completed units' measured cost**, not a measurement of the remaining work.
2. **The control arm's per-unit cost is ASSUMED equal to C3's**, because every control is a C3 variant and the controls change the drive, the response, the channel or the restored state — **not the number of trials**. The arm has never run; this is its largest single assumption.
3. **SUPERSEDED BY §5 — THE COST DOES NOT DRIFT; IT OSCILLATES OVER A ~4× RANGE, DRIVEN BY WHICH CORE CLASS A WORKER LANDS ON.** The +15% to +22% margin over the run's mean is **an arithmetic difference between two windows of an oscillating series, not a margin against a trend**, and it is therefore **not a bound in either direction**: a unit landing on an efficiency core costs 3.95× a unit landing on a performance core, for the same work. **The projection in this table is a projection onto a host state.** The measured way to remove that uncertainty is to pin the workers to the performance cores (§5), which is worth 2.28× on the reference path and is byte-for-byte output-neutral.

---

## 7. THE RESOURCE PROFILE

| the measure | the value |
|---|---|
| the peak RSS per worker | **344 – 434 MiB**, rising with the cell type |
| the write volume per cell-run | ~2.9 MB |
| the read volume per cell-run | ~72 MB |
| the run's own footprint, 62 units | **0.202 GiB** |
| **the per-unit size** | **3.3 MiB** |
| **the projected footprint at 240 units** | **0.78 GiB** |

**The run's own storage demand is negligible** — 0.78 GiB for the entire 240-unit scope. The storage pressure on this host comes from elsewhere entirely (see the storage headroom plan).

---

## 8. WHAT THIS MODEL DOES NOT COVER

- **The interruption risk.** The projection assumes the run continues. It has been interrupted three times, and the cost of an interruption is not in this model.
- **The memory ceiling's effect on the worker count.** The model projects at 3–6 workers; which of those is achievable is set by the available memory, not by this model.
- **The ALS's optimisation.** The 37% backward share in C1 is measured but not modelled as improvable — it is a separate problem.
- **Any figure the telemetry does not carry.** Everything in this document is either read from a completed unit's telemetry or derived from it by arithmetic shown here.
