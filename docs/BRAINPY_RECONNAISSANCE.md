# BrainPy reconnaissance — gates, safeguards and adoption boundary

Status: **B0 (provenance) PASS, B1 (functional + local determinism) PASS.
B2 (performance on our workload) and B3 (scientific comparison) PENDING.**

BrainPy is a candidate **experimental engine and independent learning
baseline**, not an architectural component. ALS, Icarus and the hybrid
prototype are **not modified** by anything in this phase.

## 1. Pinned provenance identity (gate B0)

| field | value |
|---|---|
| package / version | `brainpy==2.8.2` (pinned; PyPI's latest at check time was **2.9.0** — a separate candidate for later gates, not evaluated here) |
| git tag / commit | `V2.8.2` → `a13eef5aa83f1e75ebf0305ccabfb2fc4cb822c6` (default branch `main`, pushed 2026-10-25) |
| wheel sha256 | `dfc7896c8baeec64474d508aaa8ec9442e274d4bf023593a32c1aba42c30519c` |
| license | **GPL-3.0-only** (GitHub + eLife paper) |
| ecosystem | brainpy 2.8.2, brainpy-state 0.1.0 (shim), brainstate 0.5.4, braintools 0.3.0, brainunit 0.5.2, saiunit 0.5.2, brainevent 0.2.1, jax/jaxlib 0.10.2, numpy 2.4.6, scipy 1.17.1, optax 0.2.8 (30 distributions total) |
| interpreter | Python 3.11.9 in the isolated venv `.venvs/brainpy-recon` (inside this repository; gitignored) |
| hardware / platform | Windows 10 build 26300, 12 logical processors |
| backend | jax CPU, `CpuDevice(id=0)` |
| precision | **x64 DISABLED (float32 default)** — must be recorded with every run; see §4 |
| artefact | `prototypes/results/brainpy_B0_provenance.json` (per-distribution RECORD digests + PyPI wheel digests) |

Provenance identity for any future BrainPy experiment (permanent standard,
extended from the Cadence rule):

```
version + commit + dependency lockfile + source digests + hardware + backend + precision configuration + protocol digest
```

## 2. Gate B1 result — functional reproduction and local determinism (category A)

Workload: documented-style `Expon` synapse → `LIF` population (256 neurons),
200 steps at dt=0.1 ms, spike-train inputs, run in **two separate processes**.

| run | total spikes | final-V checksum | spike rate | wall |
|---|---:|---:|---:|---:|
| 1 | 3854 | 148.138641 | 0.0753 | 9.41 s |
| 2 | 3854 | 148.138641 | 0.0753 | 9.34 s |

**Cross-process deterministic: YES** (identical spikes, checksums, rate, dtype).
Artefact: `prototypes/results/brainpy_B1_functional.json`.

### 2.1 API deviations found in 2.8.2 (recorded, not hidden)

1. `bp.init.Constant(...)` yields `brainpy.math` arrays, which `brainstate`
   0.5.4's `HiddenState` **rejects** → use `braintools.init.Constant(...)`.
2. `brainstate.environ` **requires an explicit `dt`** (`bst.environ.set(dt=0.1*u.ms)`).
3. Unit discipline is strict: the `Expon` synapse's `g` in mA requires its
   input `x` to carry the same unit (mA), else a unit-mismatch error.
4. `Module.init_all_states(n)` initialises states with shape **(n, n)** → use
   the no-arg lazy `init_all_states()`.
5. `bst.transform.for_loop(net, inputs)` returned shape **(200, 256, 256)**
   where (200, 256) was expected — unexplained; per-step Module calls were used
   instead and the anomaly is recorded here.
6. `brainpy.state` exists in 2.8.2 only via the `brainpy-state 0.1.0` shim
   package; the state-based models themselves live in `brainstate`.

## 3. The four gates

| gate | purpose | exit condition | status |
|---|---|---|---|
| **B0** | provenance | reproducible environment + verified digests | **PASS** |
| **B1** | functional reproduction | documented neuron/synapse examples run with correct outputs and documented deviations | **PASS** |
| **B2** | performance on **our** workload | measured speed/memory/numerical differences vs the existing NumPy Icarus implementation on a sparse connectome workload — a fast dense simulation is not sufficient | pending |
| **B3** | scientific comparison | preregistered surrogate-gradient BPTT vs Icarus local plasticity, matched task/data/parameter counts/compute/seeds/eval criteria | pending |

B3 preregistration skeleton (to be fixed before any B3 run): equivalent task
information; matched train/eval data; reported parameter counts; comparable
computational budgets; multiple seeds; identical behavioural evaluation
criteria; BrainPy as a **comparison implementation only**, never inside the
Icarus substrate.

## 4. Numerical-portability safeguards (three separate categories)

**A. Local determinism** — repeat the same experiment; compare outputs, state
trajectories, learned parameters; record compiler and execution settings.
Done for B1 (PASS). **B. Cross-platform reproducibility** — compare CPU/GPU
where available and different JAX/XLA configurations; measure numerical and
behavioural divergence separately. Pending (we have CPU only here).
**C. Scientific equivalence** — compare behavioural conclusions, not raw
outputs; preserve the original benchmark's thresholds and decision rules;
**never substitute BrainPy outputs into existing NumPy benchmark receipts.**

Precision note: JAX defaults to float32 (x64 disabled). Every run must record
`jax_enable_x64`; B2 must measure float32 vs float64 behavioural divergence on
our LIF workload before any conclusion is drawn from a BrainPy run.

## 5. Adoption boundary (unchanged from the authorisation memo)

| area | decision |
|---|---|
| existing ALS architecture | no modification |
| existing Icarus architecture | no modification |
| hybrid integration prototype | no modification initially |
| connectome simulation | approved for isolated evaluation |
| BPTT comparison | approved for preregistered evaluation |
| replacing Icarus's simulator | **not authorised** |
| BrainPy inside the SiR runtime | **not authorised** |
| combined distributable | **not authorised** |

GPL-3.0 position: isolated research use, pinned dependency in the project-local
venv, no upstream source copied into this repository, separate process; licensing
advice required before any integrated commercial distribution. Separate
processes alone do not settle every GPL question.

## 6. Artefacts

- `prototypes/brainpy/brainpy_recon.py` — B0/B1 harness
- `prototypes/results/brainpy_B0_provenance.json`
- `prototypes/results/brainpy_B1_functional.json`


## 7. B2 preregistration (fixed before the run)

### 7.1 The three independent questions

| question | establishes | decision rule |
|---|---|---|
| **functional suitability** | BrainPy reproduces the intended sparse workload: same connectome, topology, initial state, inputs, duration | a rollout must complete and produce a non-empty raster on both scale points |
| **numerical suitability** | behaviour is preserved across float32/float64 | float64 vs the NumPy reference: raster agreement >= 0.999, per-neuron spike-count correlation >= 0.999, max abs difference of the final membrane sum <= 1e-6. float32 is reported, with no preregistered threshold (informational) |
| **practical value** | BrainPy outperforms the existing NumPy implementation **on our workload** | steady-state speedup > 1.0 **and** float64 numerical fidelity within tolerance. A faster but behaviourally different simulation is **not** an acceleration win |

### 7.2 Fairness rules

- Same connectome (the real ds007739 human connectome, 78 regions), topology,
  initial state, inputs and simulation duration for every engine.
- Equivalent sparse connectivity and update semantics: the reference implements
  the project's own SiLIF update (`u <- beta*u + (1-beta)*I`, `beta = exp(-dt/tau)`,
  spike at threshold, reset by subtraction) and BrainPy uses `LIF` with
  `tau=20 ms`, `V_th=1 mV`, `V_reset=0`, `R=1 mV/mA` so the two equations are the
  same arithmetic.
- Compilation/JIT warm-up is separated from steady-state execution: the first
  rollout is the warm-up, the median of the next two is the steady-state time.
- Peak memory, runtime and throughput are reported; three repeats per engine.
- Outputs are compared with the preregistered tolerances above and with
  scientifically meaningful observables (per-neuron spike counts, raster
  agreement, final membrane state), not aggregate spike counts alone.

### 7.3 Workload

| point | nodes | description |
|---|---|---|
| primary | 78 | the real human connectome, sparse recurrent graph, row-normalised |
| scale | 780 | 10x block-diagonal replication of the same connectome (a synthetic scale point, **not** a second connectome) |

2000 steps at dt = 0.1 ms; ten fixed source regions with a Poisson drive; one
drive amplitude, calibrated on the NumPy reference and shared by every engine.
The BrainPy engines run in **separate processes** because the x64 flag is a
global JAX configuration.

### 7.4 Scope

B2 changes nothing in ALS, Icarus or the hybrid prototype. It evaluates an
isolated experimental engine against a reference implementation of our own
semantics. No BrainPy output may enter an existing NumPy benchmark receipt.


## 8. B2 results: functionally exact, numerically exact, and NOT faster on our connectome

Workload: the real human connectome (78 regions, 360 edges, density 0.059) as a
sparse recurrent graph, plus the 780-node block-diagonal replication; 2000
steps at dt=0.1 ms; identical inputs, initial state and duration for every
engine; 3 repeats per engine with the JIT warm-up separated from steady state.

### 8.1 The measured results

| scale | engine | raster agreement | per-neuron count r | max abs final-u diff | steady-state speedup vs NumPy |
|---|---|---:|---:|---:|---:|
| 78 | BrainPy float32 | **1.000000** | 1.0000000000 | 1.82e-06 | **0.061x (16x slower)** |
| 78 | BrainPy float64 | **1.000000** | 1.0000000000 | **3.91e-14** | **0.048x (21x slower)** |
| 780 | BrainPy float32 | **1.000000** | 1.0000000000 | 2.93e-06 | **1.756x faster** |
| 780 | BrainPy float64 | **1.000000** | 1.0000000000 | **3.98e-13** | **1.345x faster** |

Spike totals are identical to the reference at both scale points (270 and 2700).

### 8.2 The three preregistered questions

| question | verdict |
|---|---|
| functional suitability | **PASS** - the intended sparse workload is reproduced exactly: raster agreement 1.000000, identical spike counts, identical per-neuron spike-count profile |
| numerical suitability (float64) | **PASS** - agreement 1.000000, correlation 1.0, final membrane difference 3.9e-14 (float32 differs by ~2e-06 in the membrane state yet produces **identical spikes**) |
| practical value | **FAIL** - under the preregistered rule (speedup > 1.0 **at every scale point** and fidelity within tolerance), BrainPy is 16-21x **slower** at 78 nodes, so the gate fails even though it is 1.35-1.76x faster at 780 nodes |

**A faster but behaviourally different simulation was not counted as a win** -
in this case the reverse happened: the behaviour is identical and the speed
depends on scale.

### 8.3 Four findings worth keeping

1. **The speed advantage is scale-dependent, and our real connectome sits on
   the wrong side of it.** At 78 regions the JIT and framework overhead
   dominates (BrainPy 0.19-0.24 s against NumPy's 0.011 s); at 780 nodes
   BrainPy is 1.35-1.76x faster. The crossover is therefore a measurable
   quantity, and our 78-region human connectome does not reach it.
2. **Importing `brainstate` silently resets `jax_enable_x64` to False.** A
   nominal float64 run becomes float32 unless the flag is re-applied *after*
   the import. This was caught only because the engine recorded its own
   `x64_enabled` and `dtype`; it is exactly the class of silent precision
   change the numerical safeguards exist to catch, and it is a portability
   hazard for any future BrainPy run.
3. **The engines are arithmetically identical.** float64 agrees with the
   reference to 4e-14, so BrainPy's LIF and our SiLIF update are the same
   computation; float32 keeps identical spikes but shifts the membrane state
   by ~2e-06 - a behavioural equivalence that would have been invisible in an
   aggregate spike count, and is visible in the membrane observable.
4. **`for_loop` must be given a lambda.** `bst.transform.for_loop(net, inputs)`
   returned shape (200, 256, 256) where (200, 256) was expected;
   `for_loop(lambda x: net(x), inputs)` is correct. Passing a state-mutating
   module directly to `jax.jit` raises `TraceContextError` - the brainstate
   transforms must be used.

### 8.4 What B2 permits, and the amendment proposed for the next run

B2 does **not** authorise BrainPy as SiR's simulation engine: on the workload
we actually have, it is slower. It **does** establish that BrainPy reproduces
our sparse LIF workload exactly, at either precision, and that it becomes
faster as the network grows.

The preregistered practical-value rule was applied as written and it **failed**
at the 78-node point. The amendment proposed for the next preregistration -
**not** applied retroactively to this result - is to make practical value
scale-dependent (a speedup requirement that applies only above a stated node
count) and to measure the crossover point directly (78 -> 780 -> 7800, with
sparse matmuls in both engines at the larger point).

Artefacts: `prototypes/results/brainpy_B2.json`, the per-engine rasters
`brainpy_b2_raster_*.npy`, the shared workload `brainpy_b2_workload.npz`.


## 9. B2b preregistration: measure the crossover (fixed before the run)

### 9.1 Purpose

B2 showed two operating regimes - framework/compilation overhead dominates on a
small network, execution efficiency dominates on a larger one - and the
preregistered practical-value rule **failed** at the 78-region point. That
failure is retained exactly as recorded; the rule is not changed retroactively.

B2b does not re-run B2's decision. It **measures the crossover** instead of
assuming it, and it measures the cost of a *complete* experimental run, which
is what matters for SiR.

### 9.2 Scales and engines

78 -> 780 -> 7800 nodes, block-diagonal copies of the same real connectome.
**Both engines use sparse matmuls at every scale**, so the comparison is
like-for-like (a dense 7800-node matrix would not fit). The reference is the
same SiLIF update in NumPy over a SciPy CSR matrix; BrainPy uses a JAX CSR
matrix inside the same brainstate `for_loop` rollout.

### 9.3 The four timings, separated

| timing | definition | why it matters |
|---|---|---|
| cold start | process start -> framework imported | what a fresh process costs before any model exists |
| JIT compile | framework imported -> first rollout finished | the one-off compilation cost |
| warm steady state | median of the rollouts after the first | the per-step execution regime |
| **total run** | the whole process | **what one experimental run actually costs** |

A simulator that is faster per step but expensive to initialise still loses on
short experiments, so the total-run comparison is the decisive one for SiR.

### 9.4 Precision is asserted, not requested

`precision_guard.guard_precision` is imported after every framework import and
called immediately before execution: it re-applies `jax_enable_x64` if the
framework reset it, **asserts** that the effective dtype is the requested one,
and returns the effective precision record for the run's provenance identity.
A run that cannot honour its requested precision fails rather than proceeding.

### 9.5 Scope

B2b changes nothing in ALS, Icarus or the hybrid prototype, and produces no
adoption decision of its own: it characterises the regime in which BrainPy
could ever be useful for us. Its output is the input to a future,
scale-aware adoption question.


## 10. B2b results: the crossover measured, and it is not where the dense result suggested

78 -> 780 -> 7800 nodes, **sparse matmuls in both engines** at every scale, each
engine in its own process, precision asserted after all imports.

### 10.1 Fidelity: perfect at every scale

| scale | raster agreement | per-neuron count r | total spikes (ref / BrainPy) | max abs final-u diff f64 |
|---|---|---:|---|---:|
| 78 | **1.000000** | 1.00000000 | 270 / 270 | 3.91e-14 |
| 780 | **1.000000** | 1.00000000 | 1050 / 1050 | 1.42e-13 |
| 7800 | **1.000000** | 1.00000000 | 1600 / 1600 | 2.27e-13 |

### 10.2 The four timings

| scale | engine | cold start | JIT compile | warm steady | total run | peak RSS |
|---|---|---:|---:|---:|---:|---:|
| 78 | NumPy (SciPy CSR) | 0.13 s | - | **0.0156 s** | **0.56 s** | 54 MB |
| 78 | BrainPy float64 | 4.83 s | 0.38 s | 0.3444 s | 6.06 s | 369 MB |
| 780 | NumPy (SciPy CSR) | 0.12 s | - | **0.0276 s** | **0.69 s** | 70 MB |
| 780 | BrainPy float64 | 4.80 s | 0.36 s | 0.3445 s | 6.03 s | 398 MB |
| 7800 | NumPy (SciPy CSR) | 0.13 s | - | **0.1230 s** | **1.62 s** | 227 MB |
| 7800 | BrainPy float64 | 6.08 s | 0.63 s | 0.6480 s | 8.25 s | 642 MB |

### 10.3 What this changes

**Against a sparse reference, BrainPy is slower at every scale we tested on
CPU**: warm steady-state by 4.5-5.3x, whole-process by 5-10x, with 2-7x the
peak memory.

That reverses B2's dense result, where BrainPy beat dense NumPy by 1.35-1.76x
at 780 nodes. The reason is that **SciPy's CSR matvec is very fast on CPU and
JAX's sparse CSR is not well optimised there**: the crossover is not a
property of BrainPy alone, it is a property of *the sparsity regime and the
backend*. Against dense NumPy, BrainPy wins at moderate scale; against sparse
NumPy/SciPy - which is what our actual workload is - it loses at every size
tested.

**The reviewer's concern about initialisation cost is confirmed empirically.**
BrainPy's cold start is a fixed 4.7-6.1 s (importing JAX and brainstate),
which dominates any short experiment regardless of per-step speed.

### 10.4 Two bugs caught by the harness, both recorded

1. **The drive amplitude was applied twice** in the BrainPy path (`ext * amp`
   on an array that had already been scaled), giving amp^2 = 4096x the
   intended drive: 19,916 spikes against the reference's 270. It was caught
   because the comparison reports spike totals, not just agreement ratios.
2. **`scipy.sparse.block_diag` keeps explicit zeros for dense blocks** (6084
   stored entries instead of 360), which would have made the "sparse" engine
   secretly dense at every scale.

Both are recorded here rather than quietly fixed, and the harness now reports
edge counts, spike totals and the effective precision on every run.

### 10.5 The precision guard, now enforced everywhere

`precision_guard.guard_precision` is called after all framework imports and
immediately before execution in every BrainPy run. It re-applies
`jax_enable_x64` if the framework reset it, **asserts** the effective dtype,
captures any float64-truncation warning, and returns the effective precision
for the run's provenance identity. A run that cannot honour its requested
precision now fails instead of proceeding silently.

### 10.6 The claim, at its true scope

BrainPy reproduces **the tested sparse LIF computation** on our workload
exactly, at either precision, at every scale tested. That establishes
numerical equivalence **for the SiLIF update and this workload** - it does
**not** establish equivalence across every Icarus operation, in particular
plasticity, refractory behaviour, event handling, or longer recurrent
trajectories.

### 10.7 What B2b permits

B2b produces **no adoption decision**; it characterises the regime. On this
host, with sparse connectivity and CPU execution, **SciPy CSR is the better
engine** and BrainPy has no performance case. BrainPy's remaining possible
advantages - GPU execution, and scale beyond 7800 nodes with sparse kernels -
are untested here (no GPU available). Its standing as an isolated research
and scaling candidate is unchanged; its standing as a performance candidate is
now bounded by measurement rather than by assumption.

Artefacts: `prototypes/results/brainpy_B2b_crossover.json`, the per-engine
rasters `brainpy_b2b_raster_*.npy`, the per-scale engine records
`brainpy_b2b_{numpy,brainpy_*}_*.json`.


## 11. B2 / B2b CLOSED: BrainPy is a faithful implementation, not a justified engine

### 11.1 The closing conclusion

> **BrainPy is a functionally faithful alternative implementation of the tested
> sparse LIF computation, but its CPU sparse backend is materially inferior to
> SciPy CSR for the tested SiR workloads. It is not justified as a replacement
> simulation engine.**

B2's practical-value failure is retained exactly as recorded; no rule was
changed retroactively.

### 11.2 What BrainPy has and has not demonstrated

| capability | finding |
|---|---|
| sparse LIF functional reproduction | **PASS** (agreement 1.000000, identical spike counts, every scale) |
| float32 / float64 fidelity for the tested workload | **PASS** (float64 final-u difference ~1e-13) |
| CPU sparse performance against SciPy CSR | **FAIL** (4.5-5.3x slower warm, 5-10x whole-process) |
| CPU memory efficiency | **FAIL** (2-7x the peak RSS) |
| GPU sparse performance | **untested** (no GPU on this host) |
| larger-scale sparse performance beyond 7800 nodes | **untested** |
| plasticity equivalence | **untested** |
| refractory / event-handling equivalence | **untested** |

The untested rows are legitimate research questions; they do not influence the
present CPU adoption decision.

### 11.3 The regression suite is now permanent

`prototypes/brainpy/test_harness_regressions.py` (run with the isolated BrainPy
venv) carries four tests, all passing:

1. **sparse blocks store no explicit zeros** - the stored edge count must equal
   the real edge count (360 per block), because a sparse data structure is not
   necessarily a sparse computation;
2. **the drive amplitude is applied exactly once** - the BrainPy and reference
   spike totals must agree, which is exactly what the double-application bug
   broke;
3. **the precision guard fails closed** - a requested float64 run that cannot
   honour the request must raise rather than proceed;
4. **the precision record separates the three precisions** - requested,
   effective-framework and observed-output are three distinct facts.

### 11.4 The three precisions in the provenance record

`precision_guard.guard_precision` now returns, separately:
`requested_precision`, `effective_framework_precision`, `observed_output_dtype`
(plus the `jax_enable_x64` flag and any float64-truncation warning). The
BrainPy venv now contains 34 distributions (pytest added for the regression
suite) and the B0 manifest was refreshed accordingly.

### 11.5 The project benefit, stated plainly

An external neuroscience framework was evaluated as a *candidate*, its useful
scope was identified (a faithful implementation; a research and scaling
candidate; a source of established neuron/synapse models and a BPTT
implementation), its limitations were measured, and a large dependency was
**not** introduced into ALS, Icarus or the Hybrid Prototype without evidence.

---

## 12. B3 preregistration: the learning-mechanism comparison

### 12.1 Purpose and the safeguard it must satisfy

B3 asks a different question from B2: not whether BrainPy is a faster
simulator, but **what gradient-based learning through a spiking network offers
that local biological-style plasticity does not** - and what each costs.

**The safeguard: the quality of the learning algorithm must be separable from
the quality of the simulator.** Otherwise an apparent BPTT advantage could be
an artefact of different numerical behaviour or simulation semantics. B3 is
therefore **factorial**: simulator x learning rule, four arms, one shared task
and one shared evaluation.

| arm | simulator | learning rule |
|---|---|---|
| A | our NumPy/SciPy LIF | local plasticity (Icarus-style) |
| B | our NumPy/SciPy LIF | surrogate-gradient BPTT |
| C | BrainPy 2.8.2 | surrogate-gradient BPTT |
| D | BrainPy 2.8.2 | local plasticity (STDP-family) |

The contrasts then read directly:

| contrast | isolates |
|---|---|
| B - A | the learning rule, in our simulator |
| C - D | the learning rule, in BrainPy |
| C - B | the simulator, under BPTT |
| D - A | the simulator, under local plasticity |

An interaction (the learning rule mattering more in one simulator) is itself a
result, and is reported rather than averaged away.

### 12.1a DESIGN CORRECTION (recorded before any B3 execution)

The factorial as first written specified a **"NumPy/SciPy LIF + BPTT"** arm.
That specification is **not implementable as written**: neither NumPy nor SciPy
provides autodiff, so a backpropagation-through-time arm cannot run on them
without importing a second autodiff stack - at which point the "simulator" is
that stack, not NumPy/SciPy.

The corrected axes, now frozen in the contract (`ARMS`) and the arm
specification, are:

| axis | levels |
|---|---|
| simulator | **our project's SiLIF substrate (torch)** and **BrainPy 2.8.2 (JAX)** |
| learning rule | local plasticity (Icarus-style in torch; STDP-family in BrainPy) and surrogate-gradient BPTT |

**Torch simulates the neurons in arms A and B, not only the learning rule.**
The NumPy/SciPy LIF remains the **fidelity reference** - the implementation
against which each simulator's dynamics are checked in the same run - and is
not an experimental arm.

The four contrasts are therefore:

| contrast | isolates |
|---|---|
| B - A | the learning rule, in our own substrate |
| C - D | the learning rule, in BrainPy |
| C - B | the simulator, under BPTT |
| D - A | the simulator, under local plasticity (with the documented Icarus-vs-STDP rule difference, which is itself a finding, not a nuisance) |

This correction changes the *simulator* axis from what was first written and
nothing else: the task, the information channels, the failure handling and the
seed list are unchanged. The contract digest was re-frozen after the
correction.

### 12.2 Matching requirements

Equivalent **task information**; matched **training and evaluation data**
exposure; explicitly reported **parameter counts** (trainable and total, per
arm); comparable **computational budgets** (wall time, peak memory); multiple
**seeds**; **identical behavioural evaluation criteria**.

**Supervision accounting is explicit.** BPTT receives the correct answer
through a supervised loss; a local mechanism learns from its own eligibility
and activity signals. These are different information channels, so B3 reports
(i) the information each mechanism receives, (ii) a matched-information
variant where one is available (for example reward-modulated local learning
against a reward-modulated loss), and (iii) the consequence of any remaining
difference. A BPTT win under a different information channel is **not**
reported as a learning-mechanism win.

### 12.3 The three measurement families

1. **Learning effectiveness** - final performance, learning speed (performance
   against training budget), generalisation (held-out conditions).
2. **Learning cost** - compute time, memory, and energy where measurable.
3. **Learning behaviour** - stability (no collapse over training), retention
   (performance after a delay), interference (between-task or between-condition
   degradation), hyperparameter sensitivity.

### 12.4 Simulation fidelity is a covariate, not an assumption

Because B2 established that BrainPy reproduces our LIF computation exactly,
every B3 arm reports its simulator's fidelity check (raster agreement and
membrane difference against the reference) **in the same run**, so that a
learning-mechanism difference can never be silently attributed to a simulation
difference. The effective precision is asserted by the precision guard in every
arm, and the requested / effective-framework / observed-output precisions are
recorded.

### 12.5 Scope and what B3 cannot do

B3 changes nothing in ALS, Icarus or the Hybrid Prototype. It is a comparison
of learning mechanisms in an isolated harness. **B3 cannot authorise replacing
Icarus's learning rule**: that would additionally require the factorial
separation above, matched information, multiple seeds and a preregistered
threshold, and even a positive BPTT result identifies where BPTT helps - it
does not by itself justify changing the substrate under test.
