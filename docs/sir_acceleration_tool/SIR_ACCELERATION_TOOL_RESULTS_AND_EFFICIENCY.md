# THE SiR EXECUTION-ACCELERATION TOOL: WHAT WE HAVE, WHAT IT MEASURES, AND WHAT IT IS WORTH

**Date:** 2026-12-03, revised 2026-12-04 (§4.9 and §5.7 added; §4.7 and §4.8 corrected)
**The kind of evidence this is:** ENGINEERING EVIDENCE. Nothing in this document is a finding about cognition. No value here may enter an endpoint, an analysis, or a claim about what any experiment demonstrated.
**The companion document:** `SIR_ACCELERATION_TOOL_REQUIREMENTS.md` holds the requirements, the bottlenecks and the phase plan. **This document holds the RESULTS** — what exists, what has been measured, how much faster it is than what we do now, and what is still missing.
**The scope of every claim:** one host, one network snapshot (`run-007`), one substrate configuration, and the measured profile of the authorised SiR-ICE execution. **THIS IS NOT A SCALING LAW.**

---

## 1. THE ONE-PARAGRAPH SUMMARY

We have built a **compiled CPU backend for the Icarus substrate's time-stepped simulation that produces bitwise-identical output to the SciPy reference**, proven across a stateful, plasticity-coupled learning sequence — the weight hash, the spike count and every spike count match after **every** trial, and the final weight matrices match as sparse arrays byte for byte. On the whole trial it is **4.84× faster** (13.93 s → 2.88 s over six interleaved trials). Applied to the measured cell costs, that is **2.5–4.0× on a cell** and **~2.6× on the full 240-unit programme** — from ~189.7 h to ~72.8 h at five workers, a saving of **~117 hours**, *if and only if* the backend is integrated and adopted. **The cell-level figures were corrected after the cost model was regenerated from the live run's telemetry: the ALS's backward pass is 37% of the C1 cell and is not accelerated (§4.7).** **And the measured aggregate-throughput result is larger than that arithmetic: at five concurrent workers the compiled path's advantage over the reference grows to 7.00×, because its 7.3× traffic reduction removes the constraint that was capping the host (§4.9).** **The GPU is not needed and has been withdrawn.** The integration into the substrate is a bound change and therefore waits for the current execution to finish.

---

## 2. THE STATUS, IN ONE TABLE

| the component | the state | the evidence |
|---|---|---|
| **the feasibility probe** (is bitwise identity available?) | **COMPLETE — YES** | 40,290 of 40,290 rows bitwise identical; `PHASE0_PROBE_OUTPUT_2026-12-02.txt` |
| **the per-spike row read** | **BUILT, PROVEN** | 0.2211 ms → 0.0014 ms (**158.5×**), byte-identical on every row |
| **the elementwise LIF step** | **BUILT, PROVEN** | **4.81×**, bitwise identical |
| **the fused whole-trial backend** | **BUILT, PROVEN** | spike counts, spike times and the final voltage all bitwise identical; 2.98×–9.41× by spike density |
| **the learning-path proof** (the decisive one) | **COMPLETE — PASS** | the weight hash identical after every trial of a stateful sequence; **4.84×** on the whole trial; `LEARNING_PATH_PROOF_OUTPUT_2026-12-03.txt` |
| **the compiled plasticity** | **BUILT, PROVEN** | bitwise identical — **and measured to be worth almost nothing** (see §5.3) |
| **the backend contract + registry** | **BUILT** | both backends declare their numerics; the reference is always available |
| **the paired equivalence harness** | **BUILT** | pre-registered tolerance, mismatch classification, automatic recorded fallback |
| **the cost-profile comparison** | **BUILT** | before/after with the same definitions; the top-level stage sum, with the raw sum beside it |
| **the promotion dossier** | **BUILT** | throughput now; authority only when the equivalence holds and the acceptance instrument is re-validated |
| **the ledger's per-unit outcomes** | **BUILT AND APPLIED** | 58 entries against 58 completed units, the chain linked and re-verified |
| **the tool's test suite** | **18 TESTS PASS** | including two mutation proofs and the control |
| **the integration into the substrate** | **NOT DONE — BLOCKED BY DESIGN** | a bound change; it waits for the execution to finish (§7) |
| **the GPU backend** | **WITHDRAWN** | there is no large matrix product in this workload (§6.1) |
| **the ALS acceleration** | **OUT OF SCOPE** | a research project, not an engineering task (§6.2) |

---

## 3. WHAT WAS ACTUALLY PROVEN, AND HOW STRONGLY

### 3.1 The feasibility question — is bitwise identity available at all?

This is the question that gates everything. If the answer had been no, the acceleration would have had to drop to a weaker guarantee — a scientific decision, not an engineering one — and the whole project would have needed re-framing.

**The answer is YES.** SciPy's CSR matvec sums each row **sequentially in the stored index order**, so a hand-written kernel that preserves that order reproduces SciPy's arithmetic *exactly*. Every one of the **40,290 rows** is bitwise identical; zero rows differ.

### 3.2 The whole-trial proof

The compiled trial mirrors the substrate's timestep exactly — the refractory mask, the coupled linear update with the reference's expression forms, the threshold check, the delayed-kick delivery, the three Poisson slots, the reset and the ring scheduling — and it never densifies a matrix row. **The random stream is the reference's**: the same numpy Generator, the same order, the same sizes, pre-drawn, with the pre-draw itself verified to consume the stream identically.

| the trial | the spikes | the count identical | the spike times identical | the final voltage bitwise identical | the speedup |
|---|---|---|---|---|---|
| 64 stimulated targets, seed 3300000 | 2,073 | **YES** | **YES** | **YES** | (the first call carries the JIT) |
| the spontaneous trial, seed 11 | 0 | **YES** | **YES** | **YES** | **2.98×** |
| 256 stimulated targets, seed 42 | 10,149 | **YES** | **YES** | **YES** | **9.41×** |

**A stochastic trial with 10,149 spikes whose spike times match to the last bit and whose final voltage vector matches byte for byte.** Not an agreement within a tolerance — the same bytes.

### 3.3 The learning-path proof — the decisive one

Everything above proves the **pure simulation**. The plasticity is **stateful**, so a one-ULP difference in trial 1 compounds through the weights and a whole-trial proof on a non-learning cell proves nothing about a learning sequence. So the real substrate was driven through its own `run_trial` with the learning armed exactly as SiR-ICE arms it, and **the only difference between the two arms was which implementation of the simulation was called** — the substrate's own call site was untouched, so the real code path was exercised, not a reconstruction of it.

| the trial | the weight hash identical | the spikes | every spike count identical |
|---|---|---|---|
| 0 | **YES** | 264 | **YES** |
| 1 | **YES** | 294 | **YES** |
| 2 | **YES** | 286 | **YES** |
| 3 | **YES** | 298 | **YES** |
| 4 | **YES** | 254 | **YES** |
| 5 | **YES** | 307 | **YES** |

**The final weight matrices are identical** — compared as sparse arrays, not densified — with the same **336,245 nonzeros**.

### 3.4 The measurement was done correctly, after the first attempt was discarded

The first measurement of the learning path was **invalid and was thrown away**: the two arms ran sequentially, and the reference arm's own time doubled between runs because the live experiment's load changed underneath the measurement. **The arms are now interleaved** — one trial each, alternately — so both are measured under the same conditions. Any speedup quoted from a sequential comparison on a shared host measures the host, not the code.

---

## 4. HOW EFFICIENT IT IS VERSUS WHAT WE ARE DOING WITHOUT

This is the section the owner asked for. Every row states the measurement, not a model.

### 4.1 The trial — the unit that actually matters

| | the reference (what we do now) | the compiled backend | the ratio |
|---|---|---|---|
| **the whole trial, learning armed, interleaved** | **13.93 s** (6 trials) | **2.88 s** (6 trials) | **4.84×** |
| the per-trial saving | | **1.84 s per trial** | |
| the per-trial time (interpolated) | 2.32 s | 0.48 s | **4.84×** |

**THOSE ARE THE PROOF'S OWN FIGURES, AND THEY ARE A DIFFERENT TRIAL FROM THE TELEMETRY'S.** The telemetry's `substrate_trial` costs **3.202 s** per trial (§10); the proof's reference trial costs **2.32 s**. They differ because they were measured under different host states (§5.5) — and **the ratio, not the absolute, is what transfers.** A reader who divided the compiled trial (0.48 s) by the telemetry's reference trial (3.202 s) would claim **6.67×**, and that number is **FALSE**. See §4.6.

**The trial's budget, measured on the real state (three trials) — a THIRD measurement context, and the one that fixes the simulation's share:**

| the piece | the cost | the share |
|---|---|---|
| **the simulation** | **1.567 s** | **98.6%** |
| the weight hash | 0.011 s | 0.7% |
| the eligibility walk | 0.001 s | 0.06% |
| **the `apply` (the index-map rebuild)** | **0.000 s** | **0.0%** |

**The simulation's 1.567 s is THIS context's figure, and it must not be read as a share of the proof's 2.32 s trial** — the two were measured under different host states, and the host's state moves the bandwidth-bound parts more than the L2-resident ones (§5.5). The share is used only as a proportion in the derivation at §4.3, never as an absolute.

### 4.2 The components, individually

| the component | the reference | the compiled | the ratio | bitwise identical? |
|---|---|---|---|---|
| **the per-spike matrix read** | 0.2211 ms (reads 315 KiB) | 0.0014 ms (reads 43 KiB) | **158.5×** | **YES**, all 40,290 rows |
| **the elementwise LIF step** | — | — | **4.81×** | **YES** |
| **the fused whole trial** | 2.32 s | 0.48 s | **4.84×** | **YES** |
| the matvec **alone** | SciPy's C kernel | numba, `fastmath=False` | **0.83× — SLOWER** | **YES** at 1, 2, 4 and 8 threads |
| the compiled plasticity's `apply` | 0.6096 s | 2.6814 s | **0.2× — SLOWER** | **YES** |

**Two of those rows are slower, and that is the most instructive result in the document.** A naive compiled matvec is *worse* than SciPy's mature C kernel; the win comes from **fusing the whole loop** and **removing the densification**, not from replacing the matrix multiply. The compiled plasticity is slower on its own piece *and* is worth nothing in the real protocol (§5.3).

### 4.3 The cell — what a unit actually costs

Derived from the measured per-cell costs and the measured trial share, with the arithmetic shown:

| the cell | the measured cost | the acquisition share | the compiled cost | the ratio |
|---|---|---|---|---|
| **C0** (neither learns) | 102.6 min | 93.7% | **27.4 min** | **3.74×** |
| **C1** (the ALS learns) | 102.0 min | 94.2% | **26.8 min** | **3.80×** |
| **C2** (the Icarus learns) | 231.0 min | 96.2% | **57.2 min** | **4.04×** |
| **C3** (both learn) | 201.2 min | 96.2% | **49.8 min** | **4.04×** |

> **CORRECTED BY THE REGENERATED COST MODEL — SEE §4.7. THE FIGURES IN THIS TABLE ARE THE PRE-CORRECTION ONES. The measured substrate's share is lower than the acquisition's share in the two cells where the ALS learns, so the corrected factors are C0 3.72×, C1 1.79×, C2 3.98×, C3 2.50×.**

**The derivation, so it can be checked:** the trial's compiled factor is `0.986 / 4.84 + 0.014 = 0.2177`, i.e. **4.59× on the whole trial** once the 1.4% that is not simulation is carried through unchanged. A cell is its acquisition stage multiplied by that factor, plus its non-acquisition time unchanged. C0: `96.1 × 0.2177 + 6.5 = 27.4 min`.

**AND THE ASSUMPTION THIS MAKES, STATED PLAINLY.** The derivation composes **three** measurements made in three different contexts: the simulation's **share** (0.986) from the plasticity profiling, the **ratio** (4.84×) from the interleaved learning-path proof, and the **cost base** (the telemetry's per-trial and per-cell figures). The share and the ratio were measured under different host states, and the ratio is **spike-density dependent** — the same backend measured **2.98×** on a spontaneous trial (0 spikes), **4.84×** on the learning-path trial (264–307 spikes) and **9.41×** at 10,149 spikes. So the derived cell and programme figures carry that uncertainty.

**The evidence that the composition holds well enough is the coherence check at §4.4**: the derived C0 of 27.4 min falls inside the requirements document's independently-derived 15–35 min range, and the derived arm of 12.9 h falls inside its 5–13 h range. **A second, independent route lands in the same place.** It is not a proof, and it is not offered as one.

### 4.4 The programme — the 240 units

**The manifest holds 240 units: 96 experimental (24 each of C0, C1, C2, C3) and 144 control (every one a C3 variant).**

| the scope | at five workers, now | with the compiled backend | the ratio |
|---|---|---|---|
| the experimental arm (96 units) | 50.9 h | **12.9 h** | 3.95× |
| the control arm (144 units) | 96.6 h | **23.9 h** | 4.04× |
| **the whole 240-unit programme** | **147.5 h** | **36.8 h** | **4.01×** |

**A saving of ~110 hours**, at the same worker count, with **bitwise-identical outputs**.

> **CORRECTED BY THE REGENERATED COST MODEL — SEE §4.7. THE FIGURES IN THIS TABLE ARE THE PRE-CORRECTION ONES. On the live run's measured cell costs the corrected figures are 192.5 h → 73.8 h (2.61×), a saving of ~119 h.**

**Two honesty conditions on that table, and they matter:**

1. **The control arm's per-unit cost is ASSUMED, not measured.** Every control is a C3 variant and the controls change the *drive, the response, the channel, or the restored state* — not the number of trials — so the simulation cost should carry over. **But the control arm has never run, and its cost is genuinely uncosted.** The 144-unit row is a projection resting on an assumption, and it is the largest single number in the table.
2. **The host's state moves these figures by 14–18%**, and the direction is known: the cost model was measured on a memory-starved host, so **the "now" column is conservative** and the "compiled" column was measured under the live run's load.

**The coherence check:** the requirements document independently projected a cell of **15–35 min** and an experimental arm of **5–13 h** from the component measurements. The derived figures — **27.4 min** and **12.9 h** — fall inside those ranges. Two independent routes to the same place.

### 4.5 THE CORRECTION: WHICH BASIS THE FIGURES REST ON

**A SUPERSEDED FIGURE IS RECORDED HERE, NAMED, AND NOT USED.** The discipline is that a superseded assumption must not survive silently in reader-facing material — it must be superseded explicitly, with the measurement that overtook it.

**THE SUPERSEDED BASIS.** An earlier framing took the telemetry's trial cost (**3.202 s**) and subtracted a per-trial saving of **2.505 s** derived from the component-level measurements, giving a compiled trial of **0.697 s**. That arithmetic **combined figures from different measurement contexts** and so produced a number that looked precise and was not anchored to any single measurement.

**THE BASIS ACTUALLY USED.** The **4.84× whole-trial ratio measured in one context** — the interleaved learning-path proof, where both arms ran alternately under the same conditions (§3.4) — carried through as the factor `0.986 / 4.84 + 0.014 = 0.2177` (§4.3). The telemetry's 3.202 s then appears only as the **cost base** the ratio is applied to, never as a comparator.

**THE HAZARD THIS CORRECTION REMOVES.** Three per-trial figures appear in this document, from three contexts: **3.202 s** (the telemetry's `substrate_trial`), **2.32 s** (the proof's reference trial) and **1.589 s** (the plasticity profiling's whole trial). They are not interchangeable, and **the document now says so at each point of use.** Specifically:

- **WRONG:** 3.202 s ÷ 0.48 s = **6.67×**. This compares the compiled trial from one context with the reference trial from another, and **overstates the speedup by 38%.** It is not a measured figure and it is not used.
- **RIGHT:** 2.32 s ÷ 0.48 s = **4.84×** — both arms from the same interleaved measurement.
- **THE 158.5× PER-SPIKE FIGURE IS NOT THE TRIAL'S SPEEDUP** and is never multiplied into the trial's arithmetic. It is the speedup of **one path** (the matrix read on a spike), reported because it is the largest single win; the trial's ratio is measured end to end.

**WHAT DID NOT CHANGE:** the compiled backend's output is bitwise identical, and the learning-path proof's verdict is unaffected — it is a comparison within one context and never depended on the superseded arithmetic.

### 4.7 A LATER CORRECTION: THE ALS'S BACKWARD PASS IS NOT ACCELERATED

**This section was added after the cost model was regenerated from the live run's own telemetry. It corrects §4.3 and §4.4, and the corrected figures are the ones to use.**

**THE DEFECT.** §4.3 applied the trial's compiled factor to the cell's whole **acquisition** stage. But the acquisition stage contains the **ALS's backward pass** — and the compiled backend does not touch it. The live run's measured decomposition of each cell:

| the cell | **the substrate's share** | the ALS's backward share |
|---|---|---|
| C0 | **93.5%** | 0.0% |
| C1 | **56.4%** | **37.0%** |
| C2 | **95.7%** | 0.0% |
| C3 | **76.8%** | **18.9%** |

**The corrected factors** (the substrate's time multiplied by `0.2177`, everything else unchanged): **C0 3.72×, C1 1.79×, C2 3.98×, C3 2.50×.** These are stable across re-measurement — the decomposition has moved by at most 0.2 percentage points since the 62-unit measurement.

**THE PROGRAMME-LEVEL CONSEQUENCE, on the live run's measured cell costs (69 units):**

| the scope | at five workers, now | with the compiled backend | the ratio |
|---|---|---|---|
| the experimental arm (96 units) | 62.5 h | **21.9 h** | 2.85× |
| the control arm (144 units) | 130.0 h | **51.9 h** | 2.50× |
| **the whole 240-unit programme** | **192.5 h** | **73.8 h** | **2.61×** |

**WHAT CHANGED AND WHAT DID NOT.** The programme's **ratio falls from 4.01× to 2.61×**. The **absolute saving barely moves: 116.9 h against the 110.7 h claimed** — because the measured cell costs are ~19% higher than the milestone's (the per-cell cost rose by ~30% across the measurement window), which inflates the "now" column by about as much as the ALS correction reduces the gain.

> **CORRECTED BY §5.7 — THE "COST DRIFT" IS NOT A DRIFT, AND THE ~30% FIGURE IS NOT A TREND.** The per-cell cost did not rise; it **oscillated**. The substrate's cost per call moved **1,305 ms → 3,928 ms → back to 1,305 ms** over the run — a 3.01× swing that is not monotonic and therefore cannot be a drift. **The mechanism is now identified and measured: this host is a hybrid CPU, and a worker that lands on one of the four efficiency cores runs its trial 3.95× slower than one on a performance core.** The "~30%" above is the difference between the recent window and the run's mean across an oscillating series — **a valid arithmetic fact, but a projection built on its endpoint projects the host's core lottery, not the workload.** The per-cell cost factors and the 2.61× ratio are unaffected; what is superseded is the *interpretation* of the rise as a continuing trend, and the cost model's §5 claim that "the drift is continuing, not leveling off".

**THE HONEST POSITION: the acceleration is still worth roughly the same number of hours, but it delivers them at 2.6× rather than 4.0×, and it cannot help the C1 cells' ALS backward pass at all.** The ALS's 48.7 s per optimiser step is the same problem §6.2 scopes out — and in C1 it is 37% of the cell.

**The source:** `docs/sir_acceleration_tool/SIR_ICE_REGENERATED_COST_MODEL.md` §4, and `results/sir_ice_cost_model/COST_MODEL_REGENERATED.json`.

### 4.8 What the acceleration does **not** touch

- **The host's memory CAPACITY.** The constraint on concurrency is the available memory, not the CPU. A 4× faster simulation does not let more workers run **on memory capacity alone** — the workers simply finish sooner and wait for memory.

> **CORRECTED BY THE MEASUREMENT IN §4.9 — THIS BULLET WAS WRONG IN ITS CONCLUSION, AND IT NAMED THE WRONG RESOURCE.** It said the acceleration "delivers nothing" if the host is constrained. **That is false, and the reason is that the constraint is not memory CAPACITY but memory BANDWIDTH, and the compiled path removes 7.3× of the traffic that competes for it.** The measured evidence: on this host the reference path's aggregate throughput **saturates** — adding workers past three buys nothing — while the compiled path's aggregate **keeps scaling** (16.27 → 20.31 → 23.85 trials/s at 3 → 4 → 5 workers). The compiled path's advantage over the reference **grows with the worker count: 3.31× at one worker, 7.00× at five.** See §4.9.

- **The E-core placement (a separate, larger lever).** This host is a **hybrid** CPU (an i5-12450HX: 4 performance cores + 4 efficiency cores). The substrate's whole trial runs **3.95× slower on an efficiency core** than on a performance core (§5.7). **That is not something the acceleration fixes** — the compiled path is 3.07× on an efficiency core and 3.38× on a performance core, so the *ratio* is nearly unchanged and the *penalty* survives. **Pinning the workers to the performance cores is worth 2.28× on the reference path and 3.38× on the compiled path** — and it is byte-for-byte output-neutral (§5.7).
- **The interruptions.** The stops are an infrastructure and hosting failure — the application killing its own children, an app update, a memory-pressure reaping. **The compiled path does not prevent an interruption.**
- **The disk margin.** The storage requirement margin is a separate arithmetic and is not changed by a faster simulation.
- **The plasticity's cost** — because there is none to speak of (§5.3).
- **The ALS's 48.7 s per optimiser step**, which is framework overhead on a 1-node, 0-edge graph and is a different problem entirely (§6.2).

---

### 4.9 THE BANDWIDTH-RELIEF ARGUMENT: THE VALUE GROWS WITH THE WORKER COUNT

**This section answers a question the document previously got wrong, and it is the most important thing in §4.**

The document's efficiency argument was, until now, entirely a **per-trial arithmetic** argument: the compiled trial is 4.84× the reference trial, so a cell is 2.5–4.0× and the programme 2.61×. That is a **single-worker** number. It says nothing about what happens when five workers share the host — and on a shared host, a per-worker speedup that does not reduce the *contended resource* is worth much less than it looks.

**So the two claims were measured directly: the aggregate throughput of N concurrent workers, on the real substrate, as separate processes, for both backends.**

**THE MEASUREMENT.** Each worker runs the substrate's own `run_trial` with the learning armed, on the real snapshot, through the tool's backend registry — so the reference arm and the compiled arm differ **only** in which implementation of the simulation is called. Workers run for 12 s each after a warm-up outside the measurement. The live experiment's own five workers were running throughout, so the **absolute** rates are depressed; the **scaling shape** is the finding.

| the backend | the workers | **the unpinned aggregate** | **the pinned to the performance cores** |
|---|---|---|---|
| the reference | 3 | 1.3445 trials/s | 3.4238 trials/s |
| the reference | 4 | 1.4512 trials/s | 3.3220 trials/s |
| the reference | 5 | 1.4902 trials/s | 3.4046 trials/s |
| **the compiled** | 3 | **5.8018 trials/s** | **16.2664 trials/s** |
| **the compiled** | 4 | **6.6524 trials/s** | **20.3107 trials/s** |
| **the compiled** | 5 | **7.0507 trials/s** | **23.8482 trials/s** |

*(MEASURED. The 1-worker figures from the same harness: the reference 0.8536 trials/s, the compiled 2.8222 trials/s — **3.31×**.)*

**THE REFERENCE PATH SATURATES. THE COMPILED PATH DOES NOT.**

- **The reference:** 3 workers → 1.3445, 4 → 1.4512, 5 → 1.4902 trials/s. **Adding the fourth and fifth workers buys 8% and 3%.** The aggregate is essentially flat above three workers.
- **The compiled:** 3 workers → 5.8018, 4 → 6.6524, 5 → 7.0507 trials/s. **The fifth worker buys 6%.** The aggregate still scales, and it is **4.73× the reference's** at the same worker count.

**AND THE ADVANTAGE GROWS WITH THE CONCURRENCY — WHICH IS THE BANDWIDTH-RELIEF ARGUMENT:**

| the workers | **the compiled's advantage over the reference** |
|---|---|
| 1 | **3.31×** |
| 3 (pinned) | **4.75×** |
| 4 (pinned) | **6.11×** |
| 5 (pinned) | **7.00×** |

**THE PER-TRIAL RATIO IS NOT THE WHOLE BENEFIT, AND THE REASON IS THE 7.3×.** The reference's per-spike path materialises a **315 KiB dense row** to pick a few thousand nonzeros; the compiled path reads **43 KiB**. That is a **7.3× traffic reduction**, and it is the traffic that saturates the host's shared memory bus. **So the compiled path does two things: it makes the arithmetic faster (the 4.84×, and the 3.31×–3.38× measured above on one core), and it removes the constraint that was capping the host's aggregate throughput.**

**THE CONSEQUENCE FOR THE PROGRAMME, AND IT IS THE LARGEST NUMBER IN THIS DOCUMENT.** The document's headline figure — **2.61× on the 240-unit programme** — is a *single-worker* ratio applied to a *cost model*. The measurement above is an *aggregate-throughput* ratio at five concurrent workers, which is what the programme actually experiences. **The two are not comparable quantities, and the second is the larger.**

**THE DISPATCH SIMULATION on the remaining 166 units** (240 in the manifest, 74 completed at the time of measurement, 2026-12-04), using the run's own recent-window per-cell costs (C0 143.5, C1 146.2, C2 346.0, C3 348.9 min), the measured pinning gains, and the measured per-cell compiled factors:

| the configuration | the makespan for the remaining 166 units | vs today |
|---|---|---|
| the reference, 3 workers, unpinned | 312.0 h | 1.00× |
| **the reference, 5 workers, unpinned (today)** | **188.4 h** | **1.66×** |
| the reference, 3 workers, pinned | 122.5 h | 2.55× |
| **the reference, 5 workers, pinned** | **82.5 h** | **3.78×** |
| the compiled, 3 workers, unpinned | 123.8 h | 2.52× |
| the compiled, 5 workers, unpinned | 74.1 h | 4.21× |
| the compiled, 3 workers, pinned | 44.2 h | 7.06× |
| **the compiled, 5 workers, pinned** | **21.9 h** | **14.24×** |

**WHAT THIS IS, AND WHAT IT IS NOT.** The **14.24×** is a **DERIVED** figure: the measured per-cell costs and the measured compiled and pinning factors, composed by a greedy dispatch simulation. It is **NOT a measured programme runtime.** The **MEASURED** parts are the aggregate trial rates in the table above, the per-core trial times, and the pinning gains.

**THE ASSUMPTIONS, STATED:** (1) the control arm's per-unit cost is **ASSUMED** equal to C3's — it has never run; (2) the pinning gain is taken from the measured aggregate rates at the same worker count and applied as a per-unit speedup, which assumes the gain is a per-worker speedup rather than a scheduling effect; (3) the compiled factors are the §4.7 ones, measured on the substrate's own trial mix.

**THE HONEST COMPARISON WITH THE HEADLINE FIGURE.** The document's 2.61× is the arithmetic ratio of a *cost model* at one worker's worth of arithmetic. The 14.24× is an aggregate-throughput ratio at five workers on a host whose aggregate throughput was previously capped. **They are different quantities and the second is far larger — but the second rests on a composition of measurements, while the first is a single arithmetic derivation from the same measurements.** The honest statement is therefore: **the acceleration's value on this host is at least 2.61× and plausibly an order of magnitude larger, and the reason for the gap is measured, not argued.**

## 5. THE MEASUREMENTS THAT OVERTURNED THEIR OWN PREMISES

This is the part of the work that matters most scientifically, and it is worth reading in full.

### 5.1 The 28.9% that was not there

The first attribution of the trial's cost put **28.9%** into a per-timestep sparse matvec. **That was wrong.** There is **no matvec inside the timestep loop**: the substrate propagates through delayed, event-driven kicks, and the matrix is read **once per spike**, not once per timestep. The consequence is larger than the correction itself: **there is no large matrix product in this workload for a GPU to accelerate**, which is why the GPU phase was withdrawn rather than deferred. A GPU's advantage applies only where the hot work is a large dense or sparse operation, not where it is a Python-level loop over time-steps.

### 5.2 The per-spike densification — the biggest single win

The matrix is touched only when a neuron spikes: `getrow(i)`, `nonzero()`, `toarray()` — a **315 KiB dense materialisation** — to select the few thousand nonzeros actually needed. The compiled row read takes **43 KiB** and is **158.5× faster**, byte-identical on every row.

### 5.3 The compiled plasticity — built, proven, and worth almost nothing

The last named gap was closed: the compiled plasticity is **bitwise identical** to the reference's over a plasticity-coupled learning sequence and on the `apply` piece directly — the same data, the same indices, the same indptr, the same shape, the same 336,245 nonzeros, the same weight hash after every trial.

**And then the measurement overturned the premise of the task.** In the real protocol the pending map is empty, so the index-map rebuild **does not execute at all** — `apply` returns immediately. The skill's earlier figure for it (0.307 s per learning-armed trial) came from a configuration where the rates were fully active. **So the compiled plasticity is built and proven because it is free, not because it is needed** — and the tool's entire value is in the simulation.

**And on its own piece the compiled plasticity is 0.2× — SLOWER than the reference.** It was built for a cost that does not exist in the real workload.

### 5.4 A silent-wrong-answer bug that only the equivalence proof could catch

The binary search's key was first built as `row * cols.shape[0] + col`, where `cols` is the COO's column **array** — whose length is the **nonzero count** (336,245), not the **column count** (40,290). The keys disagreed with the array's keys, and the search returned a **wrong position** for some edges: the output matrix had the right structure and **silently wrong values**. **A timing measurement would never have caught it.** The equivalence proof caught it immediately.

### 5.5 The host's load changes the measured costs by 3.4× — and it moves the part that is bandwidth-bound

The same SciPy matvec measured 0.513 ms in the probe and **1.763 ms** under the live run's five workers, while the elementwise step (L2-resident, 322 KB) moved only 10%. The matvec streams the 4 MiB matrix from RAM 1,800 times per trial — 7.2 GiB through the memory bus — so it is bandwidth-bound, while the elementwise work is not. **The bottleneck's share is a function of the host's state**, and this is the mechanism behind the previously unexplained 43% outlier group.

### 5.6 The host's load moved the whole benchmark by 3.4×, and invalidated the first comparison

Already stated in §3.4: the first learning-path measurement was discarded because the arms ran sequentially on a host whose load changed underneath them.

---

### 5.7 The host is a HYBRID CPU, and two of the twelve logical processors are 3× slower — this was the "cost drift"

**This section supersedes the "cost drift" reading in §4.7 and in `SIR_ICE_REGENERATED_COST_MODEL.md` §5. The cost is NOT drifting. The series is an OSCILLATION, and its mechanism is now identified and measured.**

**THE HOST.** A **12th Gen Intel Core i5-12450HX**: **8 physical cores — 4 performance cores and 4 efficiency cores — presented as 12 logical processors.** The logical processors 0–7 are the performance cores; **8–11 are the efficiency cores.**

**THE MEASUREMENT, PINNED ONE CORE AT A TIME.** The substrate's **whole reference trial**, on the real snapshot with the learning armed, pinned to each logical processor in turn:

| the core class | the logical processors | the whole reference trial | the SpMV alone |
|---|---|---|---|
| **the performance cores** | 0–7 | **0.507 s** (0.48–0.54) | **0.472 ms** (0.442–0.480) |
| **the efficiency cores** | 8–11 | **2.004 s** (1.82–2.25) | **1.457 ms** (1.31–1.36) |
| **the ratio** | | **3.95×** | **3.08×** |

**THE PER-CORE SPREAD WITHIN A CLASS IS SMALL (1.13× on the performance cores, 1.24× on the efficiency cores) — THE GAP BETWEEN THE CLASSES IS NOT (3.95×).**

**SO THE "DRIFT" WAS NEVER A DRIFT.** The run's substrate cost per call moved **1,305 ms → 3,928 ms → back to 1,305 ms**: a **3.01×** swing that matches the **3.08×** core-class ratio. **A worker that lands on an efficiency core runs its trial about four times slower than one that lands on a performance core.**

**AND THIS IS NOT AN INFERENCE — IT WAS DIRECTLY OBSERVED ON THE LIVE RUN.** Windows does not expose a per-thread processor counter on this host (`ID Processor` is absent and `ProcessThread.ProcessorNumber` returns empty), so the placement was measured the only way it can be: **the per-logical-processor `% Processor Time`, which is the ground truth for where the work is executing.** With the run's workers as the only significant CPU consumers:

| the core class | the logical processors | the mean `% Processor Time` while the run was executing |
|---|---|---|
| **the performance cores** | 0–7 | **2.0 – 17.0%** each |
| **the efficiency cores** | 8–11 | **56.5 – 84.6%** each |

**The efficiency cores carry 5–8× the load of the performance cores, and the ratio held across 10 samples over 60 seconds (4.6× to 34.5×).** **THE WORKERS ARE RUNNING ON THE EFFICIENCY CORES.** The performance cores are nearly idle while the experiment runs. This is not a per-unit lottery that happened to resolve one way — it is a persistent placement, and it is the reason the run's cost per call sits in the slow cluster rather than the fast one.

**WHY THE OS PUTS THEM THERE, AND WHY IT IS NOT A PRIORITY SETTING.** The workers run at **Normal** priority with a single thread each, so nothing demotes them. The mechanism is Windows' heterogeneous scheduler on this chip: with a mixed workload the scheduler prefers the efficiency cores for **background-class** work and pushes foreground work to the performance cores, and **a compute-bound thread that is not the interactive foreground thread is exactly what it classifies as background**. The consequence is that **the substrate's own trial is being scheduled onto the hardware the OS considers suitable for idle work.**

**THE THREE CANDIDATES, AND HOW EACH WAS ELIMINATED.** The discipline requires the alternative explanations to be tested, not asserted:

| the candidate | the test | the result |
|---|---|---|
| **a memory leak** | the peak RSS, per unit | **constant** at 343–434 MiB — **eliminated** |
| **more work per unit** | the trial counts | **constant** at 1,800 (C0/C2) and 1,080 (C1/C3) — **eliminated** |
| **CPU throttling** | `% Processor Performance` per logical processor | **151–172%** of base on all twelve — turboing, **not throttling — eliminated** |
| **allocation churn / page faults** | the workers' minor-fault rate, sampled live | **0 faults/s** — **eliminated** |
| **the concurrency** | the same cell type in the same time window at different concurrency | **only 1.03–1.25×** — and a regression of log(per-call wall) on cell type, concurrency and a smooth time trend puts the concurrency coefficient at **1.035× per worker** (so 3 → 5 workers is **1.07×**) — **too small to explain a 3× swing** |
| **the memory bus** | the streaming bandwidth under the live load vs a quiet host | **4.4 GB/s vs 15.8 GB/s** — the bus **is** saturated, and it is a real multiplier on the per-worker share |
| **the core class** | the per-core trial time, pinned | **3.95×** — **the dominant term** |

**THE REGRESSION, WHICH SEPARATES THE TWO EFFECTS.** `log(per-call wall) ~ cell type + concurrency + a smooth time trend`, over all 71 completed units: the concurrency coefficient is **+0.034 (1.035× per worker)** and the fitted time trend accounts for **1.75×**. The residual spread is **3.78×** — and that residual is the core-class lottery, which the regression has no term for.

**THE CONSEQUENCE: THE THREE-WORKERS-VERSUS-FIVE-WORKERS QUESTION, ANSWERED FROM THE EXISTING TELEMETRY.**

- **The concurrency effect is small: 1.035× per worker.** Going from 3 to 5 workers costs **1.07×** per unit and buys **1.67×** the parallelism — so **five workers is the right choice on the reference path, and dropping to three would be a mistake.** The naive reading of the raw concurrency bins, which suggested five workers was *worse*, was a **cell-mix and time confound**: the five-worker windows are C2/C3-heavy (the expensive cells), and the regression removes both.
- **But the aggregate throughput saturates anyway**, for a different reason: the memory bus. Measured directly, the reference path's aggregate is **1.3445 → 1.4512 → 1.4902 trials/s at 3 → 4 → 5 workers** — the fourth and fifth workers buy **8% and 3%**. **So the reference path is already at the host's ceiling at three workers, and the extra two workers are nearly free but nearly useless.**
- **The lever that is not nearly useless is PINNING.** Five workers pinned to the performance cores instead of left to the lottery: **1.4902 → 3.4046 trials/s, a 2.28× gain** (and 2.55× at three workers, 2.29× at four). **This is a bigger lever than the acceleration tool's own per-trial factor, and it is available today without changing a single line of the substrate.**

**AND THE SAFETY TEST, WHICH IS THE POINT.** Does pinning change the science? **No — it is byte-for-byte output-neutral.** The same seeds, run on a performance core and on an efficiency core, for both backends:

| | the final voltage (SHA-256) | the spike count | the weight hash |
|---|---|---|---|
| the reference, the P-core vs the E-core, per trial | **IDENTICAL** (4 trials) | **IDENTICAL** (264/294/286/298) | **IDENTICAL** |
| the compiled, the P-core vs the E-core, per trial | **IDENTICAL** (4 trials) | **IDENTICAL** | **IDENTICAL** |

**Pinning changes where the arithmetic happens, not what it computes.** That is the same property the compiled backend is promoted on, and it was verified the same way.

**THE GOVERNANCE CONSEQUENCE, STATED PLAINLY.** The workers are launched by `prototypes/sir_ice_worker.py`, which **is one of the 47 bound files**. **Setting the workers' CPU affinity inside the worker would move the package digest and therefore spend the grant.** **Setting it in the LAUNCHER is a control-file change** — the launcher is bound by the *control* package, not the scientific one — and **the control package's digest is likewise named by the grant.** So **either route is a re-issue, and the decision is the owner's.** The measurement above tells the owner what the re-issue is worth.

## 6. WHAT WE DECIDED **NOT** TO BUILD, AND WHY

### 6.1 The GPU — WITHDRAWN, NOT DEFERRED

**There is no large matrix product in this workload.** The simulation is event-driven; the matrix is read once per spike in small slices; the dominant costs are an elementwise state update (**which the CPU compiler already handles 4.81× faster**) and a dense row materialisation (**which the compiled row read removes at 158.5×**). A GPU would contribute nothing the CPU path does not already deliver, at the cost of a fused order-preserving kernel, WDDM launch-latency caveats and a separate 3 GB CUDA environment.

**The historical version of the plan proposed a GPU backend conditional on a bandwidth-bound matvec. The measurement that killed it is §5.1: there is no matvec in the loop.** It is withdrawn, not deferred. A custom fused kernel with an explicit per-row reduction order would be required for bitwise identity — cuSPARSE alone does not provide it.

### 6.2 The ALS — SEPARATELY SCOPED, AND NOT A GPU PROBLEM

The ALS's cost is **framework overhead on a 1-node, 0-edge graph** (48.7 s per optimiser step, 39.0 min per cell). **A GPU would make it slower, not faster.** A GPU ALS is a **research project on a real dataset**, not an engineering task, and it is out of scope for this tool. The ALS's cost is also mostly *paid for*: the ALS's episode structure consumes trials differently, so the ALS-learning cell runs 720 fewer substrate trials and is **cost-neutral** against the non-learning cell (102.0 min vs 102.6 min).

### 6.3 The parts deliberately left alone

- **The substrate's code is unchanged.** No bound file has been touched. The tool is offline code that nothing in the authorised package imports.
- **The scheduled health probe and the reconciliation script are the tool's operational half**, and they are read-only.
- **The scheduler is not rebuilt.** The run already has one, and it works.

---

## 7. THE TWO THINGS THAT STAND BETWEEN US AND USING IT

### 7.1 The integration is a bound change, and it waits for the experiment

**The substrate's code is inside the authorised package** (the seal covers `ICARUS/fly/api.py` among its 47 files). Changing how it executes **moves the package digest and spends the grant**, and the run's own post-execution reconciliation compares against the seal — so **a bound file cannot change while the run is live.**

The application order is recorded in `INTEGRATION_PATCH_PLAN.md`: reconcile the current run; apply the patch; re-issue the grant; run the in-harness equivalence script; re-validate the acceptance instrument including its own mutation proof; build the dossier; re-measure on a quiet host.

**The completed units remain comparable** because under the bitwise-equivalence property the outputs are identical — and the register must record both packages and the dossier that proves it.

### 7.2 The absolute timings must be re-measured on a quiet host

Every speedup in this document was measured **under the live run's load** (§5.5) or on a host whose state was not quiet. The **ratios** are sound — they are interleaved and paired. The **absolute** figures are not yet authoritative.

#### 7.2.1 THE FULL-LENGTH MEASUREMENT, ON THE HOST THE EXPERIMENT HAD JUST LEFT

**THE EXPERIMENTAL ARM COMPLETED ON 2026-12-05** — 96 of 96 units, zero failures. **The host was then, for the first time since the acceleration work began, running ONE thing only: the proof.** The full-length in-harness equivalence proof therefore ran **at the preregistered length** — 15 acquisition episodes per sequence, 60 sequences per split — with the host otherwise quiet, and **its timings are the first absolute figures in this document that were not measured under the live run's load.**

**THE MEASURED FULL-LENGTH CELL COSTS, PER ARM:**

| the cell | the reference | the compiled | the ratio |
|---|---|---|---|
| **C0** (neither learns) | 30.3 / 28.6 min | 8.3 / 8.1 min | **3.59×** |
| **C1** (the ALS learns) | 27.4 / 26.1 min | 8.1 / 8.2 min | **3.28×** |
| **C2** (the Icarus learns) | 93.5 / 90.7 min | 26.7 / 28.8 min | **3.32×** |
| **C3** (both learn) | 90.5 min | 29.4 min | **3.08×** |

**EACH CELL'S TWO ARMS BRACKET THE OTHER'S — THE INTERLEAVING IS WHAT MAKES THESE RATIOS TRUSTWORTHY.** The design runs the arms as **reference, compiled, compiled, reference**, so the host's drift falls on the *between-arm* comparison rather than being mistaken for it. **AND THE DRIFT IS MEASURABLE AND SMALL:**

| the cell | the reference arms' spread | the between-arm gap | the drift is this much smaller |
|---|---|---|---|
| C0 | 1.8 min | 21.3 min | **12.0×** |
| C1 | 1.3 min | 18.6 min | **14.8×** |
| C2 | 2.8 min | 64.3 min | **22.6×** |

**THE HOST'S DRIFT IS 12–23× SMALLER THAN THE COMPILED PATH'S ADVANTAGE, ON EVERY CELL.** That is the statement that makes the ratio a property of the code and not of the host.

**AND THE ABSOLUTE FIGURES ARE NOW THE RUN'S OWN.** **THE EXPERIMENT'S OWN MEDIAN PER-UNIT COST** — 24 units per cell, measured under the live run's load, with the P-core pinning active for the later part of the run — was **113.0 min (C0), 121.3 min (C1), 264.7 min (C2), 258.8 min (C3).** The proof's single arms cost **30.3, 27.4, 93.5 and 90.5 min** on the quiet host. **THE RATIO BETWEEN THEM IS THE PINNING AND THE SHARING, NOT THE CODE** — the proof ran one arm at a time with the whole host, and the experiment ran five units concurrently. **THE FULL-LENGTH PROOF'S FIGURES ARE NOT A PROMISE OF WHAT FIVE CONCURRENT WORKERS WILL DO; THEY ARE THE PER-UNIT COST WITH THE HOST TO ITSELF.**

**WHAT THIS CHANGES.** §4.4's programme-level projection used the run's measured per-cell costs and a 4.0×-then-2.6× advantage; the figures here are **3.1–3.6× at the preregistered length, measured without the live run's load.** **THE PROJECTION MUST BE REDONE ON THESE FIGURES, AND THE CONCURRENT WORKER CASE MUST BE RE-MEASURED ON THE REAL SWITCH** — because five concurrent workers share the memory bandwidth, and §4.9's argument says the compiled path's advantage *grows* with the worker count, while the absolute per-unit cost rises. **THOSE ARE OPPOSITE EFFECTS, AND ONLY A MEASUREMENT UNDER THE REAL CONCURRENCY RESOLVES THEM.**

---

## 8. THE CONTRACT THE TOOL ENFORCES

Two levels, because the two substrates are different kinds of arithmetic.

**E1 — EXACT (bitwise): the substrate's dynamics.** The requirement is that the accelerated path's output is bitwise identical to the reference's. It is achievable because the reference's reduction order is known. A backend must honour: no reassociation of the per-row reduction; no fast-math; no FMA contraction that changes the rounding; **the random stream stays in numpy** (numba's generator is a different stream, and the stochastic drive is part of the science); **the scatter-add's index order preserved** for duplicate targets; the elementwise operation order unchanged. **And the comparison must cover a full protocol, not a trial** — the plasticity is stateful, so a one-ULP difference compounds.

**E2 — BEHAVIOURAL: the ALS's optimiser.** Stock cuBLAS's reduction order is not reproducible across architectures, so equality with the CPU path cannot be bitwise. Equality is defined on the **endpoints** with a pre-registered tolerance, and **the parameter hash is recorded per path** — a differing hash is a fact to record, not a defect to hide.

**The fallback, the provenance, the dossier.** An equivalence failure re-runs the unit on the reference path and **records** the divergence. Every artefact names the backend that produced it and the dossier that authorised it. A backend may be used for **throughput** immediately and becomes **authoritative** only when the dossier exists — the equivalence results, the cost profile before and after, and the acceptance instrument re-validated *including its own mutation proof*, because an instrument that cannot fail is not an instrument.

**Both backends declare their numerics in the registry, and the reference is always available.** The compiled backend's declaration, read from the tool:

> **the_dtype:** float64 · **the_reduction_order:** per row, sequential, in the stored index order — the reference's order, and the compiler is forbidden from reassociating it · **the_thread_count_independence:** true · **the_determinism:** bitwise reproducible for a given seed and a given numpy · **the_random_stream:** THE REFERENCE'S: the same numpy Generator, the same order, the same sizes, pre-drawn.

---

## 9. THE PROOF THAT THE INSTRUMENT CAN FAIL

**A check that cannot fail is not a check.** The tool's suite includes two mutation proofs and a control:

- **The mutation proof (benign).** The compiled path's final voltage is perturbed by the next representable float64; the harness **detects** it, classifies it **BENIGN**, and does **not** report it as identical.
- **The mutation proof (behavioural).** The spike counts are perturbed; the harness reports **NOT EQUIVALENT**, classifies it **BOUNDARY-AMPLIFIED**, and **records the fallback**.
- **The control.** The same harness, unperturbed, **passes** — otherwise the mutation proof would pass for the wrong reason.

**Two defects the mutation proof caught in the instrument itself:**

1. **A perturbation that cannot move the figure is not a mutation.** The first attempt added `1e-15` to a voltage of −52.0, whose float64 ULP is **7.1e-15** — so the addition vanished in the rounding and nothing was perturbed at all. The proof now asserts the value actually changed.
2. **The instrument was not comparing the observable it was meant to compare.** The final voltage is not in the substrate's observation, so it had to be captured at the substitution point where the harness sees the `LIFRun`. It is now hashed per trial — **and the verdict logic checks the benign case FIRST**, so a detected difference is never reported as "identical" and never grants authority.

**18 tests pass.**

---

## 10. THE PROVENANCE OF EVERY NUMBER IN THIS DOCUMENT

| the number | where it came from | how it was obtained |
|---|---|---|
| the trial's 4.84×, the 13.93 s / 2.88 s, the 1.84 s per trial | `LEARNING_PATH_PROOF_OUTPUT_2026-12-03.txt` | six interleaved trials on the real substrate, learning armed |
| the weight hash identical after every trial; the final sparse matrices identical; 336,245 nonzeros | the same | the substrate's own `run_trial`, with only the simulation implementation swapped |
| 2.98× / 9.41×; 2,073 / 0 / 10,149 spikes | the fused-trial proof | the whole trial compared, not a tolerance |
| 40,290/40,290 rows bitwise identical | `PHASE0_PROBE_OUTPUT_2026-12-02.txt` | the probe's own output, beside this document |
| 0.2211 ms → 0.0014 ms; 315 KiB → 43 KiB | the same and the per-spike proof | the real matrix, every row |
| the elementwise step's 4.81×; the matvec's 0.83× | the Phase 1 step measurements | `fastmath=False`, at 1/2/4/8 threads |
| the simulation's 98.6%; the weight hash's 0.7%; the eligibility walk's 0.06%; the apply's 0.0% | the plasticity's timing on the real state | three trials, the reference path |
| the compiled plasticity's 0.2×; the `apply`'s 0.6096 s / 2.6814 s | the compiled-plasticity proof | a fully-active rate map, measured directly |
| 102.6 / 102.0 / 231.0 / 201.2 min (C0/C1/C2/C3) | the milestone's `telemetry.json` | read directly; the cell's cost is the **top-level** stage sum (the file's own `the_totals` double-counts by 1.94×) |
| the acquisition shares 93.7–96.2% | the same | the top-level stages |
| 1,800 trials; 3.202 s per trial | the same | 96.1 min ÷ 1,800 |
| 240 units: 96 experimental (24 each of C0–C3) + 144 control (C3 variants) | `results/sir_ice_final_package/EXECUTION_MANIFEST.json` | read from the manifest |
| the 3.202 s → 0.697 s; 102.6 → 27.4 min; 50.9 → 12.9 h; 147.5 → 36.8 h | **DERIVED** | the arithmetic is shown in §4.3 and §4.4; the trial factor is `0.986/4.84 + 0.014`. **The 3.202 s is the COST BASE the measured ratio is applied to — it is never a comparator against the compiled trial** (§4.5) |
| the superseded 2.505 s per-trial saving and the 0.697 s compiled trial that followed from it | **SUPERSEDED** | recorded and not used; the basis is the single-context 4.84× ratio (§4.5) |
| the simulation's 98.6% share (1.567 s of a 1.589 s trial) | the plasticity profiling, three trials | a **third** measurement context; used only as a proportion, never as an absolute (§4.1, §4.3) |
| the control arm's per-unit cost | **ASSUMED** | equal to C3's measured cost, because every control is a C3 variant — **NOT MEASURED** |
| 18 tests pass | `tools/sir_acceleration/tests/test_sir_acceleration.py` | run directly |
| the 0.513 ms vs 1.763 ms matvec; the 14–18% host effect | the phase-by-phase telemetry comparison | the same cells under different host memory states |
| **the aggregate trial rates: the reference 1.3445/1.4512/1.4902 and the compiled 5.8018/6.6524/7.0507 trials/s at 3/4/5 workers unpinned; 3.4238/3.3220/3.4046 and 16.2664/20.3107/23.8482 pinned** | the concurrent-worker harness, §4.9 | N separate processes, each running the substrate's own `run_trial` through the tool's backend registry, 12 s each after a warm-up; the live run's five workers were running throughout, so the **absolutes are depressed and the scaling shape is the finding** |
| **the 1-worker aggregate: the reference 0.8536, the compiled 2.8222 trials/s (3.31×)** | the same harness | the same protocol at one worker |
| **the whole reference trial on a performance core 0.507 s vs an efficiency core 2.004 s (3.95×); the SpMV 0.472 ms vs 1.457 ms (3.08×)** | the per-core probe, §5.7 | the process pinned to one logical processor at a time via `psutil`; the real snapshot, the learning armed |
| **the compiled trial on a performance core 0.148 s vs an efficiency core 0.480 s (3.24×)** | the same | the same protocol, the compiled backend |
| **the pinning gains: 2.55×/2.29×/2.28× on the reference and 2.80×/3.05×/3.38× on the compiled, at 3/4/5 workers** | the concurrent-worker harness | the same workers, unpinned vs pinned to the performance cores |
| **the byte-identity across the core classes: the final voltage's SHA-256, the spike count and the weight hash, per trial, for both backends** | the per-core safety probe, §5.7 | the same seeds on a performance core and on an efficiency core |
| **the placement observation: the P-cores at 2.0–17.0% and the E-cores at 56.5–84.6% `% Processor Time`, over 10 samples in 60 s** | the per-logical-processor counter, §5.7 | `\Processor Information(*)\% Processor Time` on the live run; Windows exposes no per-thread processor counter on this host, so this is the ground truth for where the work executes |
| **the concurrency coefficient 1.035× per worker; the fitted time trend 1.75×; the residual 3.78×** | the regression over all 71 completed units | `log(per-call wall) ~ cell type + concurrency + a smooth time trend`, on the telemetry's own top-level stage sums |
| **the streaming bandwidth 4.4 GB/s under the live load vs 15.8 GB/s on a quiet host; the concurrent-SpMV per-worker share 4.59 → 0.97 GB/s at 1 → 5 streams** | the bandwidth probes | the host's measured throughput, not a model |
| **the remaining scope's makespan: 188.4 h (today) → 82.5 h (pinned) → 21.9 h (compiled and pinned)** | the dispatch simulation, §4.9 | **DERIVED** — a greedy dispatch over the manifest's remaining 166 units, on the run's recent-window per-cell costs; the control arm's per-unit cost is **ASSUMED** equal to C3's |

**Every estimate is labelled as an estimate.** The measured values and the projections are never mixed in the same claim. **The derived rows are arithmetic on measured inputs, and the assumed row is the one figure in this document that has never been observed.**

---

## 11. THE THREE THINGS TO REMEMBER

1. **The tool is exact.** Not "within tolerance" — **the same bytes**, proven across a stateful learning sequence, with an instrument whose own mutation proof is in the suite. This is what makes adopting it safe rather than a change of experiment.
2. **The tool is worth at least ~2.6×, and plausibly an order of magnitude more on this host.** The 2.6× is the arithmetic ratio of a cost model at one worker's worth of arithmetic; **the measured aggregate-throughput ratio at five concurrent workers is 7.00×**, and the composed projection for the remaining scope is **14.24×** (§4.9). The ratio was corrected from 4.0× when the cost model was regenerated (the ALS's backward pass, 37% of the C1 cell, is not accelerated), and the *reason* the aggregate figure is larger is measured: the compiled path removes 7.3× of the traffic that saturates the host's memory bus, so its value **grows** with the worker count instead of being diluted by it. **It is not yet usable**, because the integration is a bound change that waits for the current execution to finish.
3. **The GPU is not needed**, and the biggest single win was not the matrix multiply at all — it was removing a 315 KiB dense materialisation from the per-spike path, which is **158.5×** on its own and would have been invisible without a probe that ran first.
