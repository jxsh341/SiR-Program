# SiR: THE EXECUTION-ACCELERATION TOOL — REQUIREMENTS AND PLAN

**Date:** 2026-12-02
**The kind of evidence this is:** ENGINEERING EVIDENCE AND A REQUIREMENTS
SPECIFICATION. Nothing in this document is a finding about cognition. No
value here may enter an endpoint, an analysis, or a claim about what any
experiment demonstrated.
**The status:** Phase 0 is COMPLETE (§4). **Phase 1 has STARTED**: its first
two critical-path steps are measured (§4.5). No authorised package has been
touched; the compiled work so far is in a separate tool prefix and touches
no bound file.
**The scope of the claim:** one host, one network snapshot (`run-007`), one
substrate configuration, and the measured profile of the authorised SiR-ICE
execution. **THIS IS NOT A SCALING LAW.** Nothing here licenses a projection
to another network, seed, host, experimental design or backend.

---

## 1. WHAT THIS TOOL IS, AND WHAT IT IS NOT

**It is not an accelerator.** There is no off-the-shelf accelerated substrate
to adopt: SiR's two substrates use different toolchains (the ALS is PyTorch,
the Icarus substrate is SciPy), so the acceleration software that exists for
machine learning does not apply to a SciPy time-stepped spiking simulation.
Any acceleration must therefore be **built**.

**It IS an invariance contract with an accelerator attached.** The purpose is
not speed; it is to make speed *safe*. The entire job of the tool is to make
one question cheap enough to ask every time:

> **Is this artefact the same artefact?**

Everything else in the tool exists to make that answer possible, checkable and
cheap. A speedup that cannot answer that question is not an optimisation — it
is a change of experiment.

**The tool's scope is deliberately narrow.** It is NOT a general acceleration
framework, NOT a GPU abstraction layer, and NOT a scheduler (the run already
has one, and it works).

---

## 2. WHY WE NEED IT

### 2.1 The measured case

The authorised execution's own telemetry says where the time goes.

| measurement | value | source |
|---|---|---|
| the acquisition stage's share of a cell | **93.8% (C0) – 96.2% (C2)** | the milestone's `telemetry.json`, top-level stages |
| `substrate_trial` inside C0 | **96.1 of 102.6 min** | the same |
| the cost of one trial | **3.202 s** (1,800 trials, 96.1 min) | the same |
| the timesteps per trial | **1,800** (`duration_ms` 180.0 at `dt_ms` 0.1) | `prototypes/sir_ice_harness.py`, `fly/dynamics/lif.py` |
| the connectome actually used | **run-007: 40,290², 336,245 nonzeros, float64, 4.00 MiB CSR** | `fly/api.py` (`BASE`) |
| the measured SpMV | **0.513 ms** (8.2 GB/s effective) | the Phase 0 probe |

**The substrate's time-stepped simulation is effectively the entire
experiment.** Any improvement to it is worth far more than any improvement to
anything else in the pipeline.

### 2.2 The cost of not doing it

- **The remaining experimental arm is projected at 32.4–37.8 h at five
  workers** (36.9–42.8 h under the +15% concurrency band), from the dispatch
  simulation validated against the measured 315.3 min milestone group.
  **The 144 control units remain uncosted** and are not in that figure.
- **The host's memory, not the worker count, is the binding constraint on
  throughput.** The available memory has ranged 0.45–4.03 GiB today; the
  storage margin (1.172 GiB, requirement-derived) was briefly unmet; the page
  file grew and consumed disk.
- **The run's cost model was measured on a memory-starved host**, so its
  figures are 14–18% conservative — good for honesty, but stale for planning.

### 2.3 The constraint that shapes everything

**The substrate's code is part of the authorised scientific path.** It is
inside the bound package (the seal covers `ICARUS/fly/api.py` among its 47
files). Therefore **any change to how it executes moves the package digest
and spends the grant.** Optimisation is not a free engineering action in this
programme; it is a re-authorisation. The tool must be built so that this cost
is paid once, deliberately, and never accidentally.

---

## 3. THE APPLICABLE BOTTLENECKS

Each row states the bottleneck, the measurement, and its provenance.

| # | the bottleneck | the measurement | the provenance |
|---|---|---|---|
| **B1** | the substrate's timestep loop is the experiment | 93.8–96.2% of a cell | the milestone telemetry |
| **B2** | **the elementwise LIF update is the majority of a trial, not the matrix multiply** | **48.1% vs 28.9%** | the Phase 0 probe |
| **B3** | the remainder is Python dispatch, the RNG, the scatter-add, the stimulus handling | **23.0%** | the Phase 0 probe |
| **B4** | the host's memory caps the concurrency | the five-worker requirement is 2.90 GiB; the host ranges 0.45–4.03 GiB | the live measurements of 2026-12-02 |
| **B5** | the bound memory guard's per-worker figure is stale | the guard says 305 MiB; the measured peak is **419–429 MiB** | the milestone's resource samples |
| **B6** | the acquisition protocol multiplies the substrate's cost | 48% of the expensive cell; 15 extra trials per sequence | the milestone telemetry |
| **B7** | the chunked dispatch has a barrier cost | 55.6 h chunked vs 45.4 h continuous at four workers (**22%**) | the dispatch simulation |
| **B8** | the ALS's cost is framework overhead, not arithmetic | **48.7 s per optimiser step** on a **1-node, 0-edge** GNN (39.0 min per cell) | the milestone telemetry; `src/m1/real_als.py` |
| **B9** | the disk is at its margin and the page file grows with memory pressure | the free space fell to 0.45 GiB (the requirement 1.172 GiB), then recovered to ~3.1 GiB | the live measurements of 2026-12-02 |
| **B10** | the per-cell cost model is measured under a host state that no longer holds | the same cells run **14–18% faster** once the host's memory is freed | the phase-by-phase telemetry comparison |

**B2 is the finding that changes the plan.** It is the reason the Phase 0
probe was run before any build.

---

## 4. PHASE 0: THE PROBE — WHAT IT MEASURED AND WHAT IT SETTLED

**The probe ran on the real connectome (`run-007`), with no installation, no
substrate instantiation and no contact with the authorised path.** Its raw
output is preserved beside this document:
`docs/sir_acceleration_tool/PHASE0_PROBE_OUTPUT_2026-12-02.txt`.

### 4.1 The decisive question: is bitwise identity available?

> Does SciPy's CSR matvec sum each row **sequentially in index order**?

**ANSWER: YES.** Every one of the **40,290 rows** is **bitwise identical**
to a plain left-to-right sum of the row's products in the stored index
order. Zero rows differ.

**This is the single most important result in this document.** It means a
hand-written CSR kernel — with reassociation forbidden — can reproduce
SciPy's arithmetic *exactly*, so an accelerated backend can be made to
produce **the same bits**, not merely a close number. The programme's
existing standard ("the cell-run artefacts must be BYTE-IDENTICAL with and
without the change") is therefore **achievable** for the substrate's
dynamics, rather than something to be argued about.

### 4.2 The trial's budget, measured

| component | per timestep | per trial (1,800 steps) | share |
|---|---|---|---|
| the elementwise LIF update | 0.856 ms | 1.542 s | **48.1%** |
| **the per-spike densification** (`getrow` + `nonzero` + `toarray` + select, 0.221 ms per spike) | — | ~0.74 s | **23.0%** |
| the remainder (the Python dispatch, the RNG, the scatter-add, the ring) | — | included above | ~23% |
| **the trial** | — | **3.202 s** | 100% |

> **CORRECTION (2026-12-02, §4.5).** This table originally attributed 28.9%
> of the trial to a per-timestep sparse matvec. **THAT WAS WRONG.** There is
> **no matvec inside the timestep loop**: `fly/dynamics/lif.py` propagates
> through delayed, event-driven kicks, and the matrix is read **once per
> spike**, not once per timestep. The 0.221 ms per spike measured below is the
> real matrix cost, and it is dominated by **densifying a 315 KiB dense row**
> (`row.toarray()`) to select a few thousand nonzeros. **The consequence for
> the plan is larger than the correction itself: there is no large matrix
> product in this workload for a GPU to accelerate, so the GPU is not the
> lever here — the compiled CPU path is the whole answer.**

### 4.3 The bandwidth ceiling

| measurement | value |
|---|---|
| the SpMV's effective bandwidth (single-threaded SciPy) | 8.2 GB/s |
| the single-core copy bandwidth | 17.3 GB/s |
| the 8-thread copy bandwidth | 28.8 GB/s |

So the SpMV reaches about half of the single-core copy bandwidth, and the
machine's multi-threaded ceiling is roughly **3.5×** the single-core one.

### 4.4 The correction this forces

**The earlier estimate — that a GPU's matrix-multiply advantage would cut a
cell from ~102 min to ~20 min — was wrong, and the probe is why we know.**

The matvec is **28.9%** of the trial, not the bulk of it. A backend that
accelerates **only** the matvec yields at most ~1.4× on a cell, not ~5×.

**The prize is in the whole time-step, not in the matrix multiply.** Two
consequences follow, and they are the plan:

1. **A compiled CPU whole-loop backend captures the majority (the 48.1%
   elementwise work) AND removes the Python dispatch (part of the 23.0%)**
   — and it can be **bitwise-identical** by construction. It is the cheaper,
   safer first step.
2. **A GPU would need a fused whole-loop kernel** (not a cuSPARSE matvec
   call), with an explicit per-row reduction order to preserve bitwise
   identity. cuSPARSE's order is not guaranteed, and this is a laptop GPU
   under WDDM, where launch latency is less predictable.**The floor for any CPU backend is the matvec alone: 0.924 s per trial, a
3.5× ceiling** before threading is considered.

### 4.5 PHASE 1'S FIRST TWO STEPS, MEASURED (2026-12-02)

The compiled backend's first two components were built in a **separate tool
prefix** (the authorised venv untouched: numpy 2.4.3, scipy 1.17.1) and
compared against the reference.

| the component | bitwise identical to the reference? | the speedup |
|---|---|---|
| the matvec (numba, `fastmath=False`, sequential) | **YES** | **0.83× — SLOWER than SciPy** |
| the matvec, row-parallel at 1/2/4/8 threads | **YES at every thread count** | 0.39–0.62× (measured under the live run's load) |
| the elementwise LIF step | **YES** | **4.81×** |

**Three findings, and they reshape Phase 1:**

1. **The central premise is now verified on real code, not on the matrix
   alone.** The compiled matvec reproduces SciPy bit for bit, *and* it does
   so at 1, 2, 4 and 8 threads — **thread-count independence holds**,
   because the rows are independent and each row's dot product stays
   sequential.
2. **The prize is exactly where the probe said it was: the elementwise step
   (48.1% of the trial) runs 4.81× faster** — while the matvec does
   not speed up at all against SciPy's mature C kernel. **A naive compiled
   matvec is the wrong target; a fused whole-loop backend is the right one.**
3. **THE HOST'S LOAD CHANGES THE MEASURED COSTS BY 3.4×, AND THE
   MEASURED SPARV IS THE PART THAT MOVES.** The same SciPy matvec measured
   0.513 ms in the Phase 0 probe and **1.763 ms** under the live run's five
   workers, while the elementwise step (L2-resident, 322 KB) moved only
   10%. **The matvec streams the 4 MiB matrix from RAM 1,800 times per trial
   — 7.2 GiB through the memory bus — so it is bandwidth-bound, while
   the elementwise work is not.** This is the mechanism behind the
   unexplained 43% outlier group (B10), and it means **the bottleneck's
   share is a function of the host's state**, not a fixed property of the
   workload.

### 4.6 THE PER-SPIKE PATH, AND THE BIGGEST SINGLE WIN (2026-12-02)

The matrix is touched only when a neuron spikes: `getrow(i)`, `nonzero()`,
`toarray()` — a **315 KiB dense materialisation** — and then a selection of
the few thousand nonzeros actually needed.

| the per-spike path | the cost | the values |
|---|---|---|
| the reference (`getrow` + `nonzero` + `toarray` + select) | **0.2211 ms** | reads 315 KiB |
| the compiled row read (the CSR row's nonzeros, directly) | **0.0014 ms** | reads 43 KiB |
| **the speedup** | **158.5×** | |

**AND IT IS BITWISE IDENTICAL: every one of the real matrix's 40,290 rows**
— the counts, the targets and the values — matches the reference's
densified selection **byte for byte**. This is the equivalence check at its
strongest: not a tolerance, not a tolerance band, the same bytes.

**THE CORRECTED PROJECTION.** The earlier 4–5× was arithmetic from the
component measurements and it was too optimistic: with the matvec unchanged
and the remainder only partly removed, the trial goes from 3.202 s to
**~1.55 s, a 2.1× speedup**, and the cell from ~102 min to ~55 min. **The
3.5× floor still holds** — it is the matvec's 0.924 s — and it becomes
reachable only with a better per-spike path or with the host quiet. **AND THE GPU'S PRIZE COLLAPSES.** The 7.2 GiB-of-matrix-traffic argument above was based on a per-timestep matvec that **does not exist** (§4.5). The matrix is read once per spike, in 43 KiB slices — there is no large dense product for a GPU to accelerate, and the GPU's only remaining contribution would be the elementwise step, which the CPU compiler already handles 4.81× faster. **The GPU is therefore NOT required for this workload, and Phase 2 is withdrawn as a plan.**

### 4.7 THE FUSED COMPILED TRIAL, AND THE WHOLE-TRIAL BITWISE PROOF (2026-12-02)

The fused compiled trial mirrors `fly/dynamics/lif.py`'s timestep exactly —
the refractory mask, the coupled linear update with the reference's
expression forms, the threshold check, the delayed-kick delivery, the three
Poisson slots, the reset and the ring scheduling — and it never densifies a
matrix row. **The random stream is the reference's**: the same numpy
Generator, the same order, the same sizes, pre-drawn (and the pre-draw is
verified to consume the stream identically).

**THE PROOF IS THE WHOLE TRIAL, NOT A TOLERANCE.**

| the trial | the spikes | the count identical | the spike times identical | the final voltage bitwise identical | the speedup |
|---|---|---|---|---|---|
| 64 stimulated targets, seed 3300000 | 2,073 | **YES** | **YES** | **YES** | (the first call carries the JIT) |
| the spontaneous trial, seed 11 | 0 | **YES** | **YES** | **YES** | **2.98×** |
| 256 stimulated targets, seed 42 | 10,149 | **YES** | **YES** | **YES** | **9.41×** |

**A stochastic trial with 10,149 spikes, whose spike times match to the last
bit and whose final voltage vector matches byte for byte.** That is the
strongest form the equivalence can take: not an agreement within a
tolerance, but the same bytes.

**THE REMAINING INEFFICIENCIES IN THE FUSED LOOP** (so the next iteration is
not a surprise): the refractory mask is currently recomputed twice per step
(the update pass and the threshold pass), and the ring is scanned across all
40,290 neurons per step rather than through a sparse per-slot target list as
the reference does. Both are refinements of the compiled loop, not changes
to its semantics, and neither can alter a single bit.

**THE CORRECTED PROJECTION, ON THE MEASUREMENT:** the trial runs 2.98× to
9.41× faster depending on the spike density, so the cell falls from
~102 min to **~15-35 min** and the experimental arm from 32-43 h to
**~5-13 h** — at five workers, on the experimental arm alone, with the 144
control units still uncosted.

### 4.8 THE LEARNING-PATH PROOF: THE DECISIVE ONE (2026-12-03)

Everything above proves the PURE SIMULATION. **This proves the learning
path**, and it is the proof that mattered: the Hebbian plasticity is
STATEFUL, so a one-ULP difference in trial 1 compounds through the weights,
and a whole-trial proof on a non-learning cell does not establish that the
compiled path stays identical across a learning sequence.

**THE METHOD.** The REAL substrate (`FlySubstrate`) is driven through its own
`run_trial` with the learning armed exactly as SiR-ICE arms it, so the real
plasticity path runs (`eligible_pairs` -> `observe_rate_pair` -> `apply`). The
ONLY difference between the two arms is which implementation of the
simulation is called: the original `simulate_lif`, or the fused compiled
trial returning the same `LIFRun`. The compiled arm is installed by
substituting the module-level name in `fly.api`, so **the substrate's own
call site is untouched and the real code path is exercised, not a
reconstruction of it.**

| the trial | the weight hash identical | the spikes | every spike count identical |
|---|---|---|---|
| 0 | **YES** | 264 | **YES** |
| 1 | **YES** | 294 | **YES** |
| 2 | **YES** | 286 | **YES** |
| 3 | **YES** | 298 | **YES** |
| 4 | **YES** | 254 | **YES** |
| 5 | **YES** | 307 | **YES** |

**The final weight matrices are identical** - compared as sparse arrays, not
densified - with the same 336,245 nonzeros.

**AND THE SPEEDUP, MEASURED CORRECTLY.** The first measurement of this
comparison was **invalid and was discarded**: the two arms ran sequentially
and the reference arm's own time doubled between runs, because the live
experiment's load changed underneath the measurement. **The arms are now
interleaved - one trial each, alternately - so both are measured under the
same conditions.**

| | the reference | the compiled |
|---|---|---|
| 6 trials, interleaved | **13.93 s** | **2.88 s** |
| **the speedup on the whole trial** | | **4.84×** |
| the per-trial difference (the plasticity's work is identical in both arms, so this IS the simulation's saving) | | **1.84 s per trial** |

**THE TWO REFINEMENTS ARE IN** and were re-verified by this proof: the
refractory mask is computed once per step, and the ring is swept through a
sparse per-slot target list as the reference does. Neither can change a bit,
and the proof says so.

**THE REMAINING GAP IS NOW NARROW AND NAMED.** What is still unproven is the
compiled version of the PLASTICITY's own hot path (the index-map rebuild and
the weight application), which is a separable piece of work; and the
integration into the substrate behind the backend contract, which is a
BOUND change and therefore waits for the experiment to finish.

### 4.9 THE TOOL ITSELF: BUILT, TESTED, AND STILL OFFLINE (2026-12-03)

**`tools/sir_acceleration/sir_acceleration.py`** (and its tests) is the tool.
It is OFFLINE code: nothing in the authorised package imports it, it touches
no bound file, and it becomes bound only when the integration is adopted.

**THE FOUR PARTS, ALL BUILT:**

| the part | what it does | the requirement |
|---|---|---|
| the backend contract | one interface; the reference (SciPy) and the compiled (numba) behind it; each declares its NUMERICS (the dtype, the reduction order, the thread-count independence, the determinism, the random stream); a registry; the reference is always available | R1, R9 |
| the paired equivalence harness | the same protocol on both paths, INTERLEAVED, with the tolerance PRE-REGISTERED, the mismatch CLASSIFIED (behavioural / boundary-amplified / benign), and an automatic, RECORDED fallback | R2, R3 |
| the cost-profile comparison | before and after with the SAME definitions - the cell's cost is the TOP-LEVEL stage sum, and the raw sum is reported beside it so the ~1.94x double-counting stays visible | R6, R11 |
| the promotion dossier | throughput at once; AUTHORITY only when the equivalence holds, the acceptance instrument is re-validated, AND its own mutation proof passes | R5 |

Plus **the ledger's per-unit outcomes** (R12): each unit's completion with its
artefact digest, for the hash-chained operational record - the writer is
UNBOUND, because a file written during a run must not move the package's
digest.

**THE TOOL'S OWN TESTS: 17 PASS.** Including the two mutation proofs and the
control:

- **The mutation proof (benign).** The compiled path's final voltage is
  perturbed by the next representable float64; the harness DETECTS it,
  classifies it BENIGN, and does not report it as identical.
- **The mutation proof (behavioural).** The spike counts are perturbed; the
  harness reports NOT EQUIVALENT, classifies it BOUNDARY-AMPLIFIED, and
  records the fallback.
- **The control.** The same harness, unperturbed, PASSES - otherwise the
  mutation proof would pass for the wrong reason.

**TWO DEFECTS THE MUTATION PROOF CAUGHT IN THE INSTRUMENT ITSELF,** both
now fixed and both worth recording:

1. **A perturbation that cannot move the figure is not a mutation.** The
   first attempt added `1e-15` to a voltage of -52.0 - whose float64 ULP is
   **7.1e-15** - so the addition vanished in the rounding and nothing was
   perturbed at all. The proof now asserts that the value actually changed.
2. **The instrument was not comparing the observable it was meant to
   compare.** The final voltage is not in the substrate's observation, so it
   had to be captured at the substitution point where the harness sees the
   `LIFRun`. It is now hashed per trial - and the verdict logic checks the
   benign case FIRST, so a DETECTED difference is never reported as
   "identical" and never grants authority.

**THE NAMED GAPS, WHICH THE DOSSIER REFUSES TO PAPER OVER:**

- the PLASTICITY's own hot path (the index-map rebuild, the weight
  application) is not compiled - the compiled backend currently uses the
  reference's plasticity around it;
- the integration into the substrate is a BOUND change, and waits for the
  experiment to finish;
- the absolute timings must be re-measured on a quiet host.

**UNTIL EVERY GAP IS CLOSED, THE DOSSIER'S VERDICT IS "THROUGHPUT ONLY" -
AND THAT IS THE POINT OF HAVING A DOSSIER.**

### 4.10 THE COMPILED PLASTICITY — BUILT, PROVEN, AND MEASURED TO BE WORTH ALMOST NOTHING (2026-12-03)

**THE LAST NAMED GAP IS CLOSED.** The compiled plasticity is built and
**PROVEN BITWISE IDENTICAL** to the reference's, over a plasticity-coupled
learning sequence and on the `apply` piece directly: the same data, the same
indices, the same indptr, the same shape, the same 336,245 nonzeros, and the
same weight hash after every trial. It is now part of the tool, with its own
test in the tool's suite (**18 tests pass**).

**WHAT IT REPLACES.** The reference's `apply` builds `pos_of` — a Python
dictionary of one `(row, col) -> position` key for **every nonzero in the
matrix**, rebuilt from scratch on every learning trial. The compiled version
looks the one edge it needs up by **binary search over the COO's sorted
`(row, col)` pairs** — O(k log nnz) instead of O(nnz) — with the
reference's update expressions unchanged and the same scipy COO→CSR output,
so the structure stays scipy's and not ours.

**AND THEN THE MEASUREMENT, WHICH OVERTURNS THE PREMISE OF THE TASK.** The
trial's own pieces, timed on the real state (three trials, the reference
path):

| the piece | the cost | the share |
|---|---|---|
| **the simulation** | **1.567 s** | **98.6%** |
| the weight hash | 0.011 s | 0.7% |
| the eligibility walk | 0.001 s | 0.06% |
| **the apply (the index-map rebuild)** | **0.000 s** | **0.0%** |

**THE INDEX-MAP REBUILD DOES NOT EXECUTE IN THE REAL TRIALS AT ALL** — the
pending map is empty, so `apply` returns immediately. The skill's earlier
figure for it (0.307 s per learning-armed trial) came from a configuration
where the rates were fully active; in the real protocol the plasticity is
**noise**, and the trial is the simulation and nothing else.

**SO THE COMPILED PLASTICITY IS BUILT AND PROVEN BECAUSE IT IS FREE, NOT
BECAUSE IT IS NEEDED** — and the tool's entire value is in the simulation
(4.84× on the whole trial, bitwise identical). **This is the measure-first
discipline paying off twice**: the eligibility walk was measured at 0.001 s
and therefore NOT compiled; the index-map rebuild was measured at 0.000 s in
the real configuration and therefore turned out not to matter.

**AND A SILENT-WRONG-ANSWER BUG THAT THE PROOF CAUGHT** — worth recording
because it is the kind that does not fail loudly: the binary search's key was
first built as `row * cols.shape[0] + col`, where `cols` is the COO's column
ARRAY — whose length is the NONZERO count (336,245), not the COLUMN COUNT
(40,290). The keys therefore disagreed with the array's keys, and the search
returned a WRONG POSITION for some edges: the output matrix had the right
structure and silently wrong values. **The equivalence proof caught it
immediately; a timing measurement would never have.**

**THE NAMED GAPS, NOW:**

- ~~the plasticity's hot path is not compiled~~ — **CLOSED** (§4.10);
- the integration into the substrate is a BOUND change, and waits for the
  experiment to finish;
- the absolute timings must be re-measured on a quiet host.

---

## 5. THE EQUIVALENCE CONTRACT — THE CORE REQUIREMENT

Two levels, because the two substrates are different kinds of arithmetic.

### E1 — EXACT (bitwise): the substrate's dynamics

- **The requirement:** the accelerated path's output must be **bitwise
  identical** to the reference path's.
- **What makes it possible (measured):** SciPy's per-row sequential index
  order (§4.1).
- **The constraints a backend must honour:**
  - no reassociation of the per-row reduction; no fast-math; no FMA
    contraction that changes the rounding;
  - **the random stream stays in numpy** (numba's generator is a different
    stream, and the Poisson kick's randomness is part of the science);
  - the scatter-add's **index order is preserved** for duplicate targets
    (the kick's accumulation order changes the floating-point result);
  - the elementwise arithmetic keeps the reference's operation order.
- **The comparison must cover a FULL PROTOCOL, not a trial.** The Hebbian
  plasticity is stateful: a one-ULP difference in trial 1 compounds through
  the weights. A single-trial comparison proves nothing.
- **The comparison must be paired and pre-registered:** the same protocol on
  both paths, the tolerance declared *before* the comparison.

### E2 — BEHAVIOURAL: the ALS's optimiser

- **Why not exact:** stock cuBLAS's reduction order is not reproducible
  across architectures, so equality with the CPU path cannot be bitwise.
- **The requirement:** equality is defined on the **endpoints** — the probe
  accuracy, the channel's delivered rate, the behavioural adaptation — with a
  **pre-registered tolerance**.
- **And the parameter hash is recorded per path.** A differing hash is a fact
  to record, not a defect to hide. The ALS's parameter hash is evidence, and
  the tool must make its provenance explicit.

### The fallback, the provenance, the dossier

- **Automatic, recorded fallback:** an equivalence failure re-runs the unit on
  the reference path and records the divergence — modelled on the
  resource-boundary refusal, which already behaves correctly.
- **Provenance on every artefact:** which backend produced it, and which
  equivalence dossier authorised that backend.
- **The promotion dossier:** a backend may be used for **throughput**
  immediately (sweeps, the cost model, exploration) and becomes
  **authoritative** only when the dossier exists — the equivalence results,
  the cost profile, and the acceptance instrument re-validated *including its
  own mutation proof*, because an instrument that cannot fail is not an
  instrument.

---

## 6. THE REQUIREMENTS

Each requirement states what must be true and how it would be checked.

| # | the requirement | how it is checked |
|---|---|---|
| **R1** | **One contract, many backends.** The ALS (PyTorch), the Icarus substrate (SciPy), a compiled CPU kernel and a GPU kernel all sit behind one interface, each declaring its numerics (dtype, reduction order, determinism, thread-count independence). | the backend registry; each backend's declaration is asserted at load |
| **R2** | **Equivalence is automatic, pre-registered and recorded.** The tolerance is declared before the comparison; the check runs inside the experiment. | the dossier's pre-registration record precedes its results by construction |
| **R3** | **Automatic, recorded fallback.** A mismatch re-runs on the reference path and is recorded. | a deliberate mismatch in the harness produces a recorded fallback, not a silent substitution |
| **R4** | **Provenance on every artefact.** Which backend, and which dossier. | every record carries the fields; the acceptance checks assert their presence |
| **R5** | **A promotion dossier gates authority.** | the acceptance instrument refuses a backend with no dossier |
| **R6** | **Measurement cannot change what it measures.** The profiler is observation-only. | the byte-identical requirement applies to the profiler; a paired run with and without it |
| **R7** | **Resource control is computed from measurement, never from constants.** The per-backend footprint is measured; the requirement is computed in code; the requirement margin and the 10× policy margin are reported separately and never mixed. | the guard's arithmetic is replaced by the measured figure; the two margins are printed separately |
| **R8** | **The authorisation chain is preserved.** The accelerated code is **bound** (a new digest, a re-issue); the run-time records are **unbound** (the ledger, the seal). | the seal covers the backend's code; the ledger and seal remain unbound |
| **R9** | **Bounded blast radius.** The accelerated path is opt-in per experiment; the reference path always remains available. | a run with no opt-in executes the reference path |
| **R10** | **Determinism is declared, not assumed.** The reduction order, the thread-count independence, the seed handling. | each backend's declaration is tested, and a mutation proof shows the test can fail |
| **R11** | **The cost model is derived, never hand-maintained.** | the projection is regenerated from the measured profiles; no figure in it is typed by hand |
| **R12** | **The operational record is complete.** Every unit's outcome is appended to the hash-chained ledger with its artefact digest. | the ledger's entry count equals the number of consumed units (today: 5 entries against 50 completed units — **an open gap**) |
| **R13** | **The tool changes no science.** | the acceptance instrument and the preregistered analysis are untouched; the endpoints are byte-identical under E1 |

### What the tool must never do

Change the science; fall back silently; make the provenance ambiguous;
require the operational record to be written by hand; or be built while an
experiment is running.

---

## 7. THE PLAN

### Phase 0 — the probe — **COMPLETE** (§4)

The two questions that gate everything else are answered: **bitwise identity
is available**, and **the elementwise LIF is the majority of the trial**.
The cost: ~20 MB of RAM, ~3 seconds, no installation, no contact with the
authorised path.

**Phase 1 — the compiled CPU whole-loop backend (the bitwise-safe first
step)** — **IN PROGRESS**: §4.5 (the matvec and the elementwise step),
§4.6 (the per-spike row read) and §4.7 (the fused trial and the
whole-trial bitwise proof) are measured. **The remaining steps are the
integration into the substrate behind the backend contract, the dossier, and
the acceptance instrument's re-validation.**

**What:** a compiled implementation of the substrate's entire time-step — the
matvec, the elementwise LIF, the refractory mask, the threshold check, the
scatter-add and the stimulus handling — with the RNG left in numpy and the
reference's arithmetic order preserved.

**Why first:** it captures the 48.1% elementwise majority and the Python
dispatch (part of the 23.0%), it is the cheaper build, and **it can be
bitwise-identical**, so the evidence is not at risk.

**The acceptance criteria:** a paired full-protocol comparison producing
**bitwise-identical artefacts**, across every cell type, with the cost
profile before and after computed with the same definitions.

**The estimate (an estimate, not a commitment):** 2–3 weeks of focused work
including the harness, the dossier and the profiler integration. **No
installations are possible while the disk's margin is 0.2 GiB** — the
build must be pure-Python (a numba-style JIT) until the host's disk is
freed.

**The consequence for the authorisation:** the backend's code is bound, so
the package digest moves and a re-issue is required. **The completed units
remain comparable**, because under E1 the outputs are identical; the register
must record that the earlier units ran under the previous package *and* that
the outputs are identical, which the dossier proves.

### Phase 2 — the GPU — **WITHDRAWN** (§4.5, §4.6)

**There is no large matrix product in this workload.** The simulation is
event-driven: the matrix is read once per spike, in small slices, and the
dominant costs are an elementwise state update (which a CPU compiler
accelerates 4.81×) and a dense row materialisation (which the compiled row
read removes at 158.5×). A GPU would contribute nothing that the CPU path
does not already deliver, at the cost of a fused order-preserving kernel,
WDDM launch-latency caveats and a separate 3 GB CUDA environment.

**The historical version of this section** proposed a GPU backend conditional
on a bandwidth-bound matvec. **The measurement that killed it is §4.5: there
is no matvec in the loop.** It is withdrawn, not deferred.
A **custom fused kernel with an explicit per-row reduction order** is
required for bitwise identity — cuSPARSE alone does not provide it. The
environment is a **separate venv** with a CUDA-enabled torch, so the
authorised CPU environment stays byte-identical. The practical caveats are
recorded in §8.

### Phase 3 — the ALS, separately scoped

The current ALS's cost is **framework overhead on a 1-node, 0-edge graph**
(B8), so a GPU would make it *slower*, not faster. A GPU ALS is a **research
project on a real dataset**, not an engineering task, and it is out of scope
for this document's phases.

### In parallel, and independent of the phases

**R12 — the ledger's per-unit outcomes.** The ledger currently records the
run's lifecycle (five entries against fifty completed units). The tool should
append each unit's outcome with its artefact digest. This is a small change to
an **unbound** writer and it closes a real gap in the operational record.

---

## 8. THE CONSTRAINTS AND THE RISKS

| the risk | the status | the mitigation |
|---|---|---|
| bitwise identity does not generalise beyond the matvec | **the matvec is measured; the elementwise path's arithmetic order is not yet verified in a compiled form** | verify each operation's order against the reference before any promotion; E1 is asserted per operation, not assumed globally |
| the RNG's stream changes | open | the RNG stays in numpy; the compiled backend consumes the same stream |
| the scatter-add's duplicate order changes | open | preserve the index order; a targeted test with duplicate targets |
| the authorisation gets tangled | open | the backend is bound; a re-issue is required; the register records both packages and the dossier proves the outputs are identical |
| the disk blocks the build | **RESOLVED** — the owner freed 4 GB; the free space is 4.45 GiB (the requirement 1.172 GiB, the margin +3.28 GiB) and numba 0.68.1 + llvmlite are installed in a **separate 206 MiB prefix**, with the authorised venv untouched and the prefix's numpy pinned to the authorised 2.4.3 |
| the tool becomes a research project | **the owner's standing directive** | the hard scope: one contract, one equivalence harness, one dossier, and no touching the science |
| the GPU is a laptop part under WDDM | open | launch latency is less predictable; a fused kernel and captured graphs are required; Phase 2 is conditional on Phase 1's profile |
| the ALS's GPU path is a distraction | open | Phase 3 is explicitly a research project, out of scope here |

---

## 9. THE CONSTRAINTS ON THE AUTHORISED EXECUTION

- **The tool's code is bound**; the run-time records are unbound. The
  distinction is the same one the programme already applies: the files
  written during a run stay unbound, and the code that decides what runs is
  bound.
- **The working tree must be clean for the gate (G3), untracked files
  included.** This document and the probe's output are therefore **committed**,
  not merely written — an untracked file would fail the next launch's gate.
- **No backend work may touch a live execution.** The Phase 0 probe read the
  connectome and the configuration and wrote only to the scratch and to this
  folder; the authorised run advanced from 46 to 50 completed units during it,
  with no interruption.
- **The measurement discipline holds here too:** the cost profile's figures
  are from one host, one snapshot, one configuration — and they are labelled
  as such, because a cost model is a hypothesis about where time goes, not a
  measurement of where time goes.

---

## 10. THE PROVENANCE OF EVERY NUMBER IN THIS DOCUMENT

| the number | where it came from | how it was obtained |
|---|---|---|
| 102.6 min (C0), 96.1 min of `substrate_trial`, 1,800 trials, 3.202 s/trial | the milestone's `telemetry.json` | read directly; the cell's cost is the **top-level** stage sum (the file's own `the_totals` double-counts by 1.94×) |
| 1,800 timesteps; `duration_ms` 180.0; `dt_ms` 0.1 | `prototypes/sir_ice_harness.py`, `fly/dynamics/lif.py` | read |
| run-007: 40,290², 336,245 nonzeros, 4.00 MiB | `fly/api.py` (`BASE`), `connectivity_matrix_signed.npz` | loaded and measured |
| the bitwise result (40,290/40,290 rows identical) | `PHASE0_PROBE_OUTPUT_2026-12-02.txt` | the probe's own output, beside this document |
| 0.513 ms, 8.2 GB/s, 17.3 GB/s, 28.8 GB/s, 0.856 ms | the same | the same |
| 48.1% / 28.9% / 23.0% | the same | the same, assembled with §4.2's arithmetic |
| the worker peak RSS 419–429 MiB; the guard's 305 MiB | the milestone's resource samples; the bound gate's own arithmetic | read |
| 32.4–37.8 h; 55.6 h vs 45.4 h | the dispatch simulation | validated against the measured 315.3 min milestone group |
| the 2.90 GiB five-worker requirement; the host's range; the storage margin | the live measurements of 2026-12-02 | the health checks, in the session record |
| the RTX 3050 Laptop's 6 GB, cc 8.6; torch 2.15.0+cpu | `nvidia-smi`; the project venv | read |

**Every estimate is labelled as an estimate.** The measured values and the
projections are never mixed in the same claim.
