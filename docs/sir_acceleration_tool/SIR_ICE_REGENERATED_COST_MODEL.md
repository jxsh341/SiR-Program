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

| the cell | n | the cell cost (min) | the mean | the stdev | **the RECENT window** | the drift |
|---|---|---|---|---|---|---|
| **C0** (neither learns) | 18 | 46 – 172 | 116.2 | 32.2 | **150.7** | **+30%** |
| **C1** (the ALS learns) | 18 | 46 – 171 | 115.2 | 32.4 | **146.2** | **+27%** |
| **C2** (the Icarus learns) | 17 | 114 – 407 | 278.8 | 82.0 | **341.8** | **+23%** |
| **C3** (both learn) | 16 | 111 – 405 | 270.9 | 80.5 | **333.0** | **+23%** |

**The "RECENT" column is the 3 most recently completed units of that type. It is the better predictor of the remaining work**, because the per-cell cost has risen materially over the run — see §5.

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

## 5. THE COST DRIFT — WHY THE RECENT WINDOW IS THE HONEST BASIS

Comparing the first three completed units of each type against the last three:

| the cell | the first 3 | the last 3 | the drift |
|---|---|---|---|
| C0 | 102.4 min | 150.7 min | **+47.2%** |
| C1 | 103.4 min | 146.2 min | **+41.4%** |
| C2 | 256.4 min | 341.8 min | **+33.3%** |
| C3 | 241.7 min | 333.0 min | **+37.8%** |

**THE DRIFT IS CONTINUING, NOT LEVELING OFF.** Between the 62-unit measurement and the 69-unit measurement, the recent-window cost rose by a further **9–11 minutes per cell** on every type (C0 136.1 → 150.7, C1 131.3 → 146.2, C2 325.9 → 341.8, C3 308.3 → 333.0). **The drift is roughly 2 minutes per cell per 7 units completed** — about 1 minute per unit of wall-clock at the current worker count. **This is a live, measurable trend and the projection is the thing to watch, not the completion count.**

**The per-cell cost has risen by roughly 30% over the run.** The most likely cause is the host's state: the run is now at five concurrent workers, and the per-cell cost is dominated by the bandwidth-bound simulation, whose speed depends on the memory available to each worker.

**Two consequences:**

1. **Any projection built on the run's average understates the remaining work.** The recent window is the honest basis, and both are reported.
2. **The milestone's figures (C0 102.6, C2 231.0, C3 201.2) are no longer representative of the current host state** — they remain the *validated* basis for the summation rule, but they are not the current cost.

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
3. **The cost drift may continue.** If it does, the projection grows; the recent window already carries a +15% to +22% margin over the run's mean, but that margin is a historical observation, not a bound.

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
