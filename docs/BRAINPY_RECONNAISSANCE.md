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
