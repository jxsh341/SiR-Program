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
