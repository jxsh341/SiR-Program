# SiR — Integrated Cognitive Learning Experiment: PERFORMANCE ASSESSMENT

**Status:** ASSESSMENT FOR OWNER REVIEW. Nothing is implemented. No experiment condition, training run,
calibration probe or new experimental measurement was executed. The preregistration, the authorization
record, ALS, Icarus, SLIC and every frozen artefact are unmodified.

**Authoritative baseline:** proposal commit `705cc5e`; preregistration commit `f733bad`. The preregistered
conditions, phases, endpoints, thresholds, seed count, statistical methods and exposure requirements are
**taken as frozen and are not re-opened here**; where this assessment needs a number the preregistration
left open, it is flagged as an owner decision rather than filled in silently.

**Measurement provenance.** All costs below marked *measured* were timed on this host on 2026-11-26 by
bounded performance probes of the **existing** code paths (three scripts in the scratch directory; no
arm structure, no learning run, no probe trial, no data generation, no results written). Costs marked
*estimated* are derived from those measurements and are labelled as such.

**Host (measured):** 12 logical cores · 15.7 GiB RAM total, **2.5 GiB available** at the time of
measurement · NVIDIA RTX 3050 (6 GB) **unused** by this workload — the pipeline is numpy/scipy plus
torch-CPU, and the ALS model is small (hidden 16), so the GPU offers no scheduling benefit here.

---

## 1. Bottleneck ranking (measured)

| # | bottleneck | measured cost | lives in | affects | confidence |
|---|---|---|---|---|---|
| **1** | **`HebbianRule.apply()` rebuilds the whole matrix on every learning-armed trial**: a COO copy (0.006 s), a fresh **{(row, col): index} Python dict over all 336,245 edges** (0.330 s in isolation), the delta fold, then `.tocsr()` — **0.307 s per armed trial** | 0.307 s/trial | **Icarus** (`fly/plasticity.py`) | the 1,800 acquisition trials of C2 and C3 only (48 of 96 cell-runs) | high (repeated, consistent) |
| **2** | **Substrate trial time**: stimulated trial (learning disarmed) **0.114 s** mean (min 0.066, max 0.163, n=5); unstimulated trial **0.217 s** mean (min 0.145, n=3) — the recurrent dynamics dominate, so an *unstimulated* trial costs ~1.9× a stimulated one | 0.114–0.217 s/trial | Icarus (`fly/dynamics/lif.py`) | all 96 cell-runs | medium (small samples) |
| **3** | **The Hybrid wrapper's per-trial overhead**: wrapper trial 0.342 s mean (min 0.186, max 0.547, n=3) against the substrate's own 0.114–0.217 s → the wrapper's own cost is **inside the substrate's variance**, and its constituent work is trivial (38 population body ids total, the membrane is not reconstructed — `_final_membrane()` returns `None`) | ≈0 net | Hybrid (`src/integration/icarus_real.py`) | — | medium |
| **4** | **Worker startup**: the Icarus shim load (snapshot + populations + correspondence) **0.806–2.459 s** warm, **10.207 s** cold; the ALS build 0.518 s | 0.8–10.2 s | both shims | once per worker process if reused | high |
| **5** | **ALS forward step** 0.00368 s mean (n=20, 1 thread) — ~30× cheaper than a substrate trial; ALS **training** adds a backward pass (~3× forward) over ~1,800 updates per cell-seed | ≈20 s/cell-seed (est.) | ALS | all 96 | medium (training is an estimate) |
| **6** | **Checkpoint round trip**: ALS model state save 0.0225 s + load 0.0068 s, 40,966 bytes; the Icarus's matrix copy (pristine/reset) 0.0023 s | ≈0.03 s | both | 3 interruptions per cell-seed | high — **checkpointing is not a bottleneck** |
| **7** | **Per-trial matrix hash** (`weight_matrix_hash`, produced by every observation): 0.0048 s mean (n=5) | 0.005 s/trial | Icarus (`fly/training.py`, `fly/api.py`) | all trials | high — **not a bottleneck** |
| **8** | **Evidence serialisation and ledger**: per-sequence records plus one ledger per cell-run | < 1 s/cell-run (est.) | Harness | all | low (estimate) |
| **9** | **Memory**: per-worker peak RSS **305 MiB** (32 MiB baseline → 224 MiB after the substrate load → 305 MiB after a matrix rebuild) | 305 MiB/worker | — | **binds the worker count** | high |

### 1.1 The cost model that follows from those measurements

Per cell-seed the preregistered design runs **1,800 acquisition trials + 360 probe trials** (15
acquisition episodes × 60 sequences × 2 phases, plus 2 probe trials × 60 sequences × 3 probe phases),
plus the **unstimulated gap trials** between acquisition and probe. Writing **G** for the number of
unstimulated substrate trials per probe (see §6 — **the preregistration does not specify G**):

| cell group | acquisition | probes | gap | ALS training (est.) | total |
|---|---|---|---|---|---|
| C0, C1 (learning disarmed) | 1,800 × 0.114 = 205 s | 360 × 0.114 = 41 s | 60·G × 0.217 = 13.0·G s | ≈20 s | **≈266 + 13.0·G s** |
| C2, C3 (learning armed) | 1,800 × (0.114 + 0.307) = 758 s | 41 s | 13.0·G s | ≈20 s | **≈819 + 13.0·G s** |

Whole run set (48 disarmed-learning cell-runs + 48 armed): **≈52,051 + 1,249·G s ≈ 14.5 h + 0.35·G h**
of CPU, i.e. **≈18.6 h at G = 12** and **≈24.9 h at G = 30** on one worker.

**This exceeds the preregistered envelope** (16.1 h sequential, computed at 0.279 s/trial with no gap
term). The preregistration's own clause applies: *"if the measured cost exceeds this envelope, the
execution stops and the owner decides; the design is never silently shortened."* This assessment is that
decision input. **No seed count, episode count, condition, phase, trial or endpoint is reduced anywhere
in this assessment.**

## 2. Safe optimisation shortlist

Each item states: expected saving · numerical/behavioural semantics · exposure and state isolation ·
equivalence evidence required · whether it can be implemented without changing the preregistration.

### O1 — Reuse the immutable substrate and ALS structures per worker *(Hybrid, safe)*
Load the snapshot, the populations, the correspondence and the ALS once per worker and reuse them across
the cell-runs that worker executes, restoring the pristine matrix and a fresh ALS between runs.
1. **Saving:** 0.8–10.2 s per cell-run → **1.3–16 min** over 96 runs (small; the point is that the
   startup is not repeated 96 times).
2. **Semantics:** unchanged — the matrix is restored from the pristine copy and the ALS is re-initialised
   per cell-run; the structures reused are read-only.
3. **Exposure / isolation:** unchanged — every cell-run still starts from a pristine substrate and a
   fresh ALS.
4. **Equivalence evidence:** bit-identical weight-matrix hash, identical population membership and an
   identical ALS parameter hash for one reused worker versus one freshly loaded worker.
5. **Preregistration:** unchanged.

### O2 — Pin one compute thread per worker *(Hybrid, safe)*
Set `OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and torch threads to 1 per worker
process.
1. **Saving:** not a direct saving but a **contention guard** — the substrate's numpy/scipy calls and
   the ALS's torch calls would otherwise each try to use the whole 12-core host, so 4–8 workers would
   oversubscribe rather than scale. The avoided slowdown is not measurable without running the workload
   and is therefore not claimed as a saving.
2. **Semantics:** the substrate's stochasticity comes from a **per-trial seed** (`np.random.default_rng`
   per call) and the ALS's training from its own seeded generator; both are thread-count independent in
   intent, but numpy's threaded reductions can in principle reorder float operations — hence the
   equivalence test below.
3. **Exposure / isolation:** unchanged.
4. **Equivalence evidence:** bit-identical spike counts and weight hash for the same five seeded trials
   at one thread versus the default thread count.
5. **Preregistration:** unchanged.

### O3 — Append-only, incremental evidence writing *(Hybrid, safe)*
Write each sequence's record and ledger line as it completes; write the completion marker last.
1. **Saving:** seconds. Its value is that a five-hour run cannot lose completed work.
2. **Semantics:** unchanged.
3. **Exposure / isolation:** unchanged.
4. **Equivalence evidence:** the assembled evidence file is byte-identical to one written in a single
   batch at the end.
5. **Preregistration:** unchanged.

### O4 — Run the 96 independent cell-runs concurrently *(Hybrid, safe; the largest available lever)*
1. **Saving:** **18.6 h → ≈5.4 h wall** at 4 workers (G = 12), or ≈7.2 h at G = 30 — the single largest
   saving available without touching either substrate.
2. **Semantics:** unchanged — each cell-run is a separate process with its own substrate instance and
   its own ALS instance.
3. **Exposure / isolation:** strengthened, not weakened — separate processes cannot share mutable state.
4. **Equivalence evidence:** a cell-run's artefacts must be byte-identical to the same cell-run executed
   alone (one A/B pair per condition).
5. **Preregistration:** unchanged — 12 seeds, 2 restarts, 4 cells, every phase and every endpoint stand.

### O5 — Precompute the quantiser's column indices per worker *(Hybrid, safe, minor)*
1. **Saving:** ≈0 as measured — the wrapper's own overhead is inside the substrate's variance and the
   populations hold 38 body ids in total. Included only because it belongs in O1's per-worker setup.
2. **Semantics:** unchanged (the quantiser's delivered rates must be bit-identical).
3. **Exposure / isolation:** unchanged.
4. **Equivalence evidence:** bit-identical quantisation reports for identical drives.
5. **Preregistration:** unchanged.

### O6 — Hoist the edge-index map out of `HebbianRule.apply()` *(Icarus-side: NOT ADOPTED here)*
The `pos_of` dictionary over 336,245 edges is rebuilt on every learning-armed trial although the matrix
structure is invariant (plasticity never creates or removes edges).
1. **Saving if adopted:** ≈0.307 s × 1,800 × 48 armed cell-runs ≈ **7.4 h of CPU** — it would take the
   run set from ≈18.6 h to **≈11.3 h** of CPU (≈3.2 h wall at 4 workers).
2. **Semantics:** the same edge positions and the same deltas → a bit-identical matrix; but it changes
   the **substrate's own code**.
3. **Exposure / isolation:** unchanged.
4. **Equivalence evidence:** a multi-trial acquisition block must yield a bit-identical weight-matrix
   hash and identical cue-only responses versus the current implementation; the Icarus suite (206 tests
   at `be845c0`) must pass; the substrate's own claim audit must remain clean.
5. **Preregistration:** unchanged — **but it is not implementable under the current constraints**, which
   forbid modifications to Icarus. It is therefore **a design change requiring separate review and the
   Icarus agent's ownership**, not an implementation optimisation. It is listed so the owner can decide
   on it explicitly.

### O7 — Avoid the per-trial weight hash *(Icarus-side: NOT PROPOSED)*
Measured at 0.0048 s per trial — **not a bottleneck**; no change is proposed.

### Explicitly excluded, with the reason
- **Cross-cell response caching** — inadmissible: the four cells have *different* states (C1/C3's ALS
  weights differ from C0/C2's; C2/C3's acquired matrix differs from C0/C1's), so a cached response
  would be a response to a different state. It would weaken exposure equivalence.
- **float32 matrices, batched substrate stepping, a shortened gap, fewer trials, fewer seeds, fewer
  cells, dropping restarts, early stopping, fewer ALS training epochs** — each is either on the owner's
  prohibited list or changes the substrate's numerics. None appears anywhere in this plan.
- **Reusing a partially written run directory after a failure** — prohibited by the failure rule (§3.4).
- **Changing the learning rule, update order, or any substrate behaviour** — prohibited, and not needed:
  every saving above is achieved in the Hybrid, by scheduling, or by an explicitly separate substrate
  decision.

## 3. Execution scheduler

### 3.1 Unit of work and independence
One unit = one **cell-run** = (seed, restart, cell) → **96 units**. Each unit is independent by
construction: its own process, its own substrate instance, its own ALS instance, its own output
directory. No unit shares mutable state with another, so concurrency cannot create contamination.

### 3.2 Queue and ordering
A single work queue of 96 cell-runs, ordered by **seed → restart → cell, with C0 and C1 before C2 and
C3** (the cheap cells first). Two consequences: the measured cost is confirmed early against the
preregistered envelope, and a seed's four cells complete close together so the exposure-ledger
comparison for that seed happens promptly.

### 3.3 Worker-count comparison (measured constraints)

Wall-clock projections use a parallel-efficiency allowance of ~8% at 2 workers, ~15% at 4, ~25% at 6 and ~30% at 8
(contention and, at 6–8, memory pressure).

| workers | RAM (305 MiB each) | CPU (1 thread each + pinned ALS) | GPU | projected wall (G=12) | verdict |
|---|---|---|---|---|---|
| 1 | 0.31 GiB | 1/12 | unused | 18.6 h | reference |
| 2 | 0.60 GiB | 2/12 | unused | ≈10.1 h | safe, leaves the machine mostly idle |
| **4** | **1.19 GiB** | **4/12** | unused | **≈5.4 h** | **RECOMMENDED** — RAM has headroom against the 2.5 GiB available, CPU is ample, and it leaves room for the ALS's training phase and the OS |
| 6 | 1.79 GiB | 6/12 | unused | ≈3.9 h | admissible **only** behind a free-RAM guard: the 2.5 GiB available reading fluctuates |
| 8 | 2.38 GiB | 8/12 | unused | ≈3.0 h | **not admissible on this host as it stands** — 8 × 305 MiB = 2.38 GiB exhausts the 2.5 GiB available before the OS, the ALS training phase and the rebuild temporaries are accounted for |

**The binding constraint is memory, not CPU.** Maximum concurrency does not produce maximum throughput
here: 8 workers would be memory-starved, and 6 is only conditionally safe.

### 3.4 Failure recovery (predetermined)
A failed cell-run is **restarted from scratch** in a **fresh process** under the same
(seed, restart, cell) identity. It is **never resumed** from a partially modified state. Maximum **2
restarts**; after that the cell-run is recorded as **FAILED** and the run set is reported as incomplete
— never silently dropped, never substituted with another cell's data, and never excluded from the
denominator. A partially written output directory is **quarantined** (renamed with a `.failed` suffix)
and is never reused; the worker writes a completion marker last, and a unit counts as complete only if
the marker, the ledger and every participation receipt are present.

### 3.5 Evidence integrity under concurrency
Each cell-run writes to its own directory under the existing `results/` convention, append-only (§O3),
with the completion marker written last. A worker performs a pre-flight check before each unit
(substrate pristine weight hash, ALS starting-checkpoint digest, both external repositories clean at
their recorded commits, the preregistration's digest unchanged) and writes a post-flight receipt. The
fail-closed verifier re-checks every artefact after the run set completes, exactly as the preregistration
requires. No worker writes outside its own directory.

## 4. Scientific validity

Every proposed optimisation was checked against the owner's prohibited list:

| prohibited | status |
|---|---|
| reducing the 12 seeds | **not done** — 12 seeds × 2 restarts × 4 cells = 96 cell-runs stand |
| reducing the 15 acquisition or adaptation episodes | **not done** — 15 per sequence per phase stands |
| removing conditions, phases, trials or endpoints | **not done** — C0–C3, P1–P4, every trial and every endpoint stand |
| weakening exposure equivalence | **not done** — the ledger's exact-equality rule is unchanged; the scheduler only decides *when* a cell-run executes |
| sharing learned state across conditions | **not done** — separate processes, separate substrate instances; cross-cell caching is explicitly excluded (§2) |
| changing learning rules, update order or substrate behaviour | **not done** — no substrate code is touched; O6 is classified as a design change, not an optimisation |
| dropping independent repetitions | **not done** — restarts and seeds are unchanged |
| changing statistical thresholds or analysis methods | **not done** — untouched |
| introducing early stopping that changes the preregistered sample | **not done** — the scheduler runs all 96 units; only a *failed* unit is retried, and a permanently failed unit is reported as failed |
| replacing measured evidence with estimates or cached results | **not done** — every number in §1 is a measurement of the existing code; the estimates are labelled, and the *scientific* evidence is produced by the preregistered run set, not by any optimisation |

**Classification of changes that would alter experimental semantics:** none of O1–O5 does. **O6 would
change the substrate's implementation (not its semantics) and is therefore a design change requiring
separate review and the Icarus agent's ownership.**

## 5. Implementation efficiency — one coordinated task

The three preregistered changes are developed as **one change set on one branch, with one review cycle**,
in this order:

1. **Icarus learning-control pass-through** (`src/integration/icarus_real.py`) — arm/disarm,
   `acquire`, `present_cue`, `erase`, `save_checkpoint` — with its contract test (the probe path must
   leave the weight hash unchanged when disarmed).
2. **ALS checkpoint/restore pass-through** (`src/integration/als_real.py`) — model, optimiser, config and
   **RNG state**, with its cross-process bit-identical restore test.
3. **The harness** — the condition matrix, the four phases, the exposure ledger, the participation
   receipts, the interruption, the independent scorer and the fail-closed verifier, plus the scheduler.

Doing the two small pass-throughs *inside* the same change set as the harness means the harness's first
end-to-end dry run exercises both, so the integration is reviewed once instead of three times.

**Reuse, not duplication:** the existing adapter, the two real-substrate shims, the
`PopulationRateQuantiser`, the anatomical correspondence, the shared-state bus, the held-out evaluation
protocol, the `prototypes/verify_e0.py` verifier pattern, the `prototypes/stage17_worker.py` worker
pattern and the `results/` artefact convention are all reused as they are. **No new codebase, evidence
framework, journal layer, state-management layer or abstraction is proposed**; the only new artefacts are
the harness module, its tests, the verifier and the scheduler.

**Milestone:** one implementation freeze with a checker, then — and only then — the execution grant
against the post-implementation digests, exactly as the preregistration's ordering requires.

**Estimated implementation effort (an estimate, not a measurement):** ≈5–8 engineer-days — harness ≈3–5 d
(condition matrix, phases, ledger, receipts, interruption, scorer), pass-throughs ≈0.5–1 d each,
verifier + scheduler ≈0.5–1 d, dry run + freeze ≈0.5–1 d — plus an independent review window of ≈2–3
days. Confidence: **low-to-medium**.

## 6. A preregistration gap this assessment surfaced

**The gap length `G` — the number of unstimulated substrate trials between acquisition and probe — is
not specified in the preregistration, and it is not in its cost envelope.** It is a *semantic* parameter:
it is the retention delay, and it is what makes the retention measurement meaningful. Its cost is
**13.0 s per cell-seed per unit of G**, i.e. **10.4 h of CPU across the run set at G = 30** (4.2 h at G = 12). The
preregistration's envelope (16.1 h) omitted it, which is why the measured model exceeds it.

**This is not an optimisation matter and is not resolved here.** The owner must fix `G` by a written
preregistration amendment (with the rationale and the resulting cost restatement) before the
implementation begins; E2-A's measured window (12 ALS steps ≈ 600 ms, bounded by the substrate's
transient signature) is the relevant precedent, but choosing `G` is an owner decision about the
experiment, not about performance.

## 7. Revised elapsed-time estimate

| scenario | CPU (G=12 / G=30) | wall @ 4 workers | confidence |
|---|---|---|---|
| **A — as designed, no code change** (single worker) | 18.6 h / 24.9 h | 18.6 h / 24.9 h | medium (per-trial costs from small samples) |
| **B — with the scheduler only** (recommended) | 18.6 h / 24.9 h | **≈5.3 h / ≈7.1 h** | medium |
| **C — B plus the Icarus-side optimisation O6** *(requires a separate authorisation)* | 11.3 h / 17.5 h | **≈3.2 h / ≈5.0 h** | low-to-medium (depends on an unapproved substrate change) |
| **D — 6 workers instead of 4** *(RAM-guarded)* | as B | ≈3.9 h / ≈5.2 h | low (memory availability fluctuates) |

**Implementation:** ≈5–8 engineer-days + ≈2–3 days of independent review (estimate, low-to-medium
confidence).

**Total elapsed, implementation through completed run set:** ≈8–11 calendar days of implementation and
review, then **≈5.4 h** (B, G=12) or **≈7.2 h** (B, G=30) of execution at the recommended 4 workers —
or ≈3.2 h / ≈5.0 h under scenario C.

## 8. Recommendation and the decisions this assessment needs

**Recommendation.** Implement the three preregistered changes as one coordinated task with the scheduler
built in (scenario B), and run the 96 cell-runs at **4 concurrent workers** with one thread per worker,
append-only evidence, and the predetermined restart rule. That is the largest reduction available
**without touching either substrate** and without changing a single preregistered measurement.

**Decisions for the owner, in order:**

1. **Fix `G` by a preregistration amendment** (§6), and restate the cost envelope with it. This is
   required before implementation: the gap is a semantic parameter and the current envelope is exceeded.
2. **Decide on O6** (§2): the Icarus-side index-map hoist, worth ≈7.4 h of CPU (≈2.1 h of wall at 4
   workers), which needs a separate authorisation and the Icarus agent's ownership. **Not proposed for
   implementation under the current constraints.**
3. **Note the worker-count ceiling** (§3.3): on this host, 8 workers is memory-infeasible (2.44 GiB
   against 2.5 GiB available) and 6 is RAM-guarded. If more parallelism is wanted later, the honest
   route is to free memory or reduce the per-worker footprint — **not** to reduce the scientific workload.

**Nothing in this assessment changes the preregistered design, and no authorisation flag is set or
requested by it.** Any implementation or execution requires its own explicit grant against exact verified
digests.
