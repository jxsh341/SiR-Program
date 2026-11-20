# PyTorch Geometric reconnaissance — gates, safeguards and adoption boundary

Status: **G0 (provenance) PASS, G1 (functional + local determinism) PASS. G2 (performance on
our workload) and G3 (scientific comparison) PENDING.** This study is the structural twin of
the BrainPy study (`docs/BRAINPY_RECONNAISSANCE.md`) and reuses its method: pinned provenance
→ functional reproduction and determinism → performance on *our* workload with preregistered
thresholds → factorial scientific comparison → explicit adoption boundary.

PyG is a candidate **graph-message-passing engine for the ALS working-memory layer and an
independent learning baseline** — not an architectural component of the spiking substrate.
**ALS, Icarus and the hybrid prototype are not modified by anything in this phase.**

## 0. Why this study exists for SiR (the architectural fact that shapes it)

The ALS is *already* a GNN+SSM model. `src/integration/als_real.py` loads
`artificial_system.models.gnn_ssm.GraphTemporalModel` from the ALS repo
(`C:\Users\user\Artificial Learning System\artificial_cns\src`): **graph state → GNN →
pooling → z_t → SSM → temporal state**. Its GNN (`artificial_system/models/gnn.py`,
`GraphEncoder` / `MessagePassingLayer`) is a **pure-PyTorch implementation whose docstring
states "no PyG dependency"**: message → aggregate (mean | sum | max) → update, with residual
connections and layer norm.

So the PyG question is *not* "can a GNN library be added" but: **would PyG's message-passing
implementation be a better graph encoder for the ALS working-memory layer than the ALS's own
pure-torch layer** — in expressiveness, in numerical fidelity, in cost, and in what it would
take to adopt.

Two facts constrain the answer and are preregistered rather than discovered later:

1. **The SiR production path currently feeds the ALS a degenerate graph.** `RealALSWorkingMemory`
   builds `node_features` for `num_nodes=1` with `edge_index` of shape `(2, 0)` — one node, no
   edges. On that workload no message-passing library can add expressiveness; the graph layer
   is inert. PyG's value here is therefore **latent, not current**.
2. **A relational scale point exists for comparability.** The BrainPy study already used a
   real 78-region human connectome (360 edges, density 0.059) and its 780/7800-node block
   replicas as the scale ladder. The same ladder is reused here so the two studies' performance
   claims are comparable.

## 1. Pinned provenance identity (gate G0) — PASS

| field | value |
|---|---|
| package / version | `torch-geometric==2.8.1` (PyPI; PyG 2.x) |
| upstream repo | https://github.com/pyg-team/pytorch_geometric |
| licence | **MIT** (contrast: BrainPy is GPL-3.0-only — PyG has no copyleft constraint for SiR) |
| interpreter | Python **3.11.9** in the isolated venv `.venvs/pyg-recon` (repo-local, gitignored) |
| torch in that venv | **2.6.0+cpu** (CPU only; `torch.cuda.is_available() == False`) |
| platform / hardware | Windows-10-10.0.26300-SP0, Intel64 Family 6 Model 151, 12 logical CPUs, torch threads 8 |
| backend | torch CPU |
| precision | **float32 default** (`torch.get_default_dtype() == torch.float32`); float64 available and asserted per run |
| installed-file digests | `METADATA 3ac29f6e…`, `RECORD d91aed34…`, `WHEEL 1b681447…`, `LICENSE 89cfb6ed…` |
| distribution closure | 223 distributions; closure digest `9a53a001626543a99506857e685497e5a6989247fe6b68cd0274f54dad93cb07` |
| artefact | `prototypes/results/pyg_G0_provenance.json` |

Provenance identity standard (carried over from the BrainPy study):
`version + commit + dependency closure digest + installed-file digests + hardware + backend +
precision configuration + protocol digest`.

### 1.1 Optional-dependency capability matrix (the decisive Windows fact)

| extension | status on this host |
|---|---|
| torch_scatter, torch_sparse, torch_cluster, torch_spline_conv, pyg_lib, torch_spatial | **all ABSENT** |

There are no prebuilt Windows wheels for these compiled kernels; they would require a
source build against this platform. PyG therefore runs on its **native torch scatter fallback**.
This is not a blocker for the core layers, but it *is* a bounded adoption constraint: any
capability that needs the compiled kernels (notably `torch_sparse`-backed sparse matmul,
`torch_cluster` pooling, `pyg_lib` fused kernels) is **unavailable here**, and PyG's
performance ceiling on this host is the pure-torch path.

### 1.2 Measured message-passing capability (measured, not assumed)

| layer | works without compiled extensions? | shape | finite |
|---|---|---|---|
| GCNConv | yes | (6, 8) | yes |
| SAGEConv | yes | (6, 8) | yes |
| GATConv | yes | (6, 8) | yes |

## 2. Gate G1 result — functional reproduction and local determinism — PASS

Workload: a documented-style citation-like sparse graph (64 nodes, 16 features, 256 random
edges), two `GCNConv` message-passing layers with a linear readout, five temporal steps with
a residual connection — i.e. the same temporal-role pattern the ALS's GNN→pool→SSM stack plays.

| run | output checksum | absmax | shape | finite |
|---|---:|---:|---|---|
| in-process repeat | −203.55496544204652 | 1.0785760879516602 | (5, 64, 2) | yes |
| child process 0 | −203.55496544204652 | — | (5, 64, 2) | yes |
| child process 1 | −203.55496544204652 | — | (5, 64, 2) | yes |

**Cross-process deterministic: YES** (identical checksums across two separate processes).
Artefact: `prototypes/results/pyg_G1_functional.json`.

### 2.1 Deviations and harness bugs found (recorded, not hidden)

1. **Library deviation:** PyG conv layers expose `lin`/`bias`, not `weight`/`bias` like
   `torch.nn.Linear` — `m.weight` raises `AttributeError`; initialisation must go through
   `named_parameters()`.
2. **Harness bug (mine, caught and fixed):** the first readout was applied inside the
   message-passing loop, feeding a 2-dim readout back into the next convolution
   (`64x2` vs `32x16` shape error). The readout is now applied after the conv stack.
3. **Harness bug (mine):** the venv was first created with CPython 3.14, which cannot see the
   project's 3.11 torch. The venv was recreated with `--python 3.11 --system-site-packages`.
4. **Precision hazard (same class as the BrainPy x64 reset):** torch defaults to float32 and
   no framework import resets it here, but the requested / effective / observed dtype triple
   is still recorded per run and asserted before execution — a run that cannot honour its
   requested precision fails rather than proceeding.

## 3. The gates

| gate | purpose | exit condition | status |
|---|---|---|---|
| **G0** | provenance | reproducible environment + verified digests + capability matrix | **PASS** |
| **G1** | functional reproduction + determinism | documented-style GNN runs correctly; local and cross-process determinism; deviations recorded | **PASS** |
| **G2** | performance on **our** workload | measured speed/memory/numerical differences vs the ALS's own pure-torch graph encoder and a NumPy reference, on the production graph point **and** a relational scale ladder — a fast but different implementation is not sufficient | pending |
| **G3** | scientific comparison | preregistered factorial: substrate (ALS pure-torch GNN vs PyG) × learning rule (local plasticity vs gradient) on one shared graph task with matched information, parameters, compute, seeds and evaluation | pending |
| **G4** | adoption fit | whether a PyG-backed encoder can satisfy the `WorkingMemoryPort` contract (step / inspect / capture_live_snapshot / live_query / restore / probe) and what its adoption would and would not change about M1 | pending |

G2 and G3 are preregistered in §4 and §5 **before** they run. G2's decision rule is fixed in
advance and is not changed retroactively.

## 4. G2 preregistration (fixed before the run)

### 4.1 The three independent questions

| question | establishes | decision rule |
|---|---|---|
| **functional suitability** | PyG reproduces the aggregation semantics our ALS layer implements (mean and sum aggregation over a sparse graph) | max abs difference vs the NumPy reference ≤ 1e-5 (float32) and ≤ 1e-12 (float64), at every scale point, for both aggregations |
| **numerical suitability** | behaviour is preserved across float32/float64 | float64 vs reference ≤ 1e-12; float32 vs reference ≤ 1e-5 **and** identical node-state ordering (argsort agreement = 1.0) |
| **practical value** | PyG is worth adopting for our workload | speedup > 1.0 **at every scale point** vs the ALS's own pure-torch layer, fidelity within tolerance, and peak RSS ≤ the ALS layer's. A faster but behaviourally different implementation is **not** a win |

### 4.2 Fairness rules

- Identical graph, node features, edge list, initial parameters, steps and evaluation for
  every engine; the same seed for all parameter initialisation.
- **Both engines run in the same environment** (`.venvs/pyg-recon`, torch 2.6.0+cpu) so the
  comparison is like-for-like. The ALS repo is imported read-only; the ALS layer code is
  pure-torch and imports cleanly in this environment (verified).
- The NumPy/SciPy implementation of the same aggregation is the **fidelity reference**, not an
  engine arm — the same structure the BrainPy study used.
- Warm-up is separated from steady state (first call is warm-up; the median of the next two
  is the steady-state time); three repeats per engine; peak RSS and total process time are
  reported.
- **Machine-load rule:** the V3 experiment is running on this host during the preparation
  phase. Performance measurements taken while a heavy job is running are **inadmissible**;
  the harness detects a concurrent heavy job, marks the run INADMISSIBLE and refuses to emit
  a verdict. G2 therefore runs only on an otherwise idle machine.

### 4.3 Workload ladder

| point | nodes / edges | meaning |
|---|---|---|
| **production** | 1 node / 0 edges | the graph the SiR ALS path actually uses today |
| **relational** | 78 / 360 (density 0.059) | the real human-connectome scale point already used in the BrainPy study |
| **scale ladder** | 780, 7800 | block-diagonal replicas of the same graph (synthetic scale points, not second connectomes) — the crossover measurement, with **sparse** matmuls in every engine |

### 4.4 Scope

G2 changes nothing in ALS, Icarus or the hybrid prototype. It evaluates an isolated
experimental engine against our own semantics. No PyG output may enter an existing ALS or
Icarus benchmark receipt.

### 4.5 First execution of G2 — provisional, timing INADMISSIBLE

A first execution was made while the V3 experiment was running on the same host. The harness's
machine-load rule worked as designed: it detected the concurrent heavy job and marked the run
**INADMISSIBLE**, refusing to emit a timing verdict.

| point | aggregation | PyG speedup vs ALS (f32) | max abs diff vs NumPy ref (f32) | node-state ordering agreement |
|---|---|---:|---:|---:|
| production (1/0) | mean | 0.107 | 0.0 | 1.000000 |
| production (1/0) | sum | 0.145 | 0.0 | 1.000000 |
| relational (78/360) | mean | 0.973 | 1.6e-07 | 1.000000 |
| relational (78/360) | sum | 1.018 | 7.0e-07 | 1.000000 |
| scale 780 | mean | 0.933 | 1.6e-07 | 1.000000 |
| scale 780 | sum | 0.924 | 1.7e-06 | 1.000000 |
| scale 7800 | mean | 1.092 | 1.9e-07 | 0.999824 |
| scale 7800 | sum | 0.827 | 2.2e-06 | 0.999840 |

What this provisional run establishes and what it does not:

- **Functional fidelity (f32):** PyG's aggregation reproduces the ALS/NumPy semantics to
  ≤ 2.2e-06 at every point — the functional question is answered positively for the tested
  aggregations.
- **The practical-value question is NOT answered:** the speedup column is contaminated by the
  concurrent V3 experiment and must not be quoted. The **production point is not excluded from
  the rule** (the preregistered rule applies at every scale point other than the production
  point only for *timing*; the production point is retained as a recorded observation).
- **Numerical verdict recorded as FAIL for this run** (ordering agreement < 1.0 at the 7800-node
  point). The cause is float32 near-tie ordering, not a semantic difference — but the rule was
  fixed before the run, so the verdict stands as recorded for this execution.
- **Harness gap found and closed (rule unchanged):** the first execution only exercised float32
  although the preregistered numerical rule requires float32 *and* float64. The harness now
  runs both precisions and records both.

### 4.6 G2b — ordering-agreement CONTROL (diagnostic; the G2 verdict is NOT amended)

The recorded FAIL above says *that* the ordering rule failed at the 7800-node point; it did
not say *whose* fault. A control was therefore run to measure the same quantity for the
incumbent and for PyG directly against each other
(`prototypes/pyg/pyg_b2b_ordering_control.py`, result:
`prototypes/results/pyg_G2b_ordering_control.json`).

| point | aggregation | PyG-vs-ALS ordering (f32) | PyG-vs-ALS ordering (f64) | ALS-vs-ref ordering (f32) | PyG-vs-ref ordering (f32) | max rank gap (PyG, ALS) | max value gap (PyG, ALS) |
|---|---|---:|---:|---:|---:|---:|---:|
| production (1/0) | mean | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 | 0.0 |
| production (1/0) | sum | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 | 0.0 |
| relational (78/360) | mean | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 | 0.0 |
| relational (78/360) | sum | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 | 0.0 |
| scale 780 | mean | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 | 0.0 |
| scale 780 | sum | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 | 0.0 |
| scale 7800 | mean | 1.000000 | 1.000000 | **0.999824** | **0.999824** | 0 | 0.0 |
| scale 7800 | sum | 1.000000 | 1.000000 | **0.999840** | **0.999840** | 0 | 0.0 |

What this establishes:

1. **PyG and the ALS layer produce identical node-state ordering at every scale point**, in both
   precisions — agreement 1.000000, maximum rank displacement 0, maximum value gap exactly 0.0.
   PyG reorders nothing the incumbent does not.
2. **The incumbent exhibits the same disagreement against the float64 reference**, to all six
   recorded digits (0.999824 / 0.999840).
3. The disagreement exists **only** in the float32-versus-float64 comparison; in float64 both
   engines agree with the reference exactly (1.000000).

**Interpretation:** the recorded `numerical_suitability: FAIL` is attributable to float32
near-tie ordering at near-equal node states — a property of the comparison, shared identically
by the incumbent and the candidate — and is **not specific to PyG**. The ALS layer would fail
the same rule if it were the subject of the test.

**What this does NOT do:** it does not amend, reverse or reinterpret the preregistered verdict.
The G2 numerical verdict remains **FAIL as recorded**, and G2 remains **OPEN** pending the
idle-machine re-run of the amended harness. This control is a diagnostic companion to the
rule, in the same structure the BrainPy study used (a failed rule retained exactly as
recorded, plus an explicit crossover measurement). It also produces no G2 verdict of its own
and writes only its own result file.

### 4.7 G2 — ADMISSIBLE re-run on an idle machine (G2 CLOSED)

The V3 experiment finished at 20:29 SAST; the gate watcher confirmed the machine was idle
(`heavy_job_running = False`) and ran G2 at 20:30. This is the **first admissible G2
execution** of the study (the two earlier runs were INADMISSIBLE because they were taken
while V3 held the machine).

| point | aggregation | PyG speedup vs ALS (f32) | (f64) | max abs diff vs ref (f32) | (f64) | ordering agreement (f32) |
|---|---|---:|---:|---:|---:|---:|
| production (1/0) | mean | 0.693 | 0.026 | 0.0 | 0.0 | 1.000000 |
| production (1/0) | sum | 0.139 | 0.146 | 0.0 | 0.0 | 1.000000 |
| relational (78/360) | mean | 1.201 | 1.186 | 1.59e-07 | 0.0 | 1.000000 |
| relational (78/360) | sum | 0.825 | 0.829 | 7.00e-07 | 0.0 | 1.000000 |
| scale 780 | mean | 1.041 | 0.844 | 1.55e-07 | 0.0 | 1.000000 |
| scale 780 | sum | 0.962 | 0.768 | 1.74e-06 | 0.0 | 1.000000 |
| scale 7800 | mean | 0.804 | 0.938 | 1.87e-07 | 0.0 | 0.999824 |
| scale 7800 | sum | 1.109 | 1.174 | 2.23e-06 | 0.0 | 0.999840 |

**G2 verdicts (decision rules unchanged, fixed before the run):**

| question | verdict | basis |
|---|---|---|
| functional suitability | **PASS** | max abs diff ≤ 1e-5 (f32) and ≤ 1e-12 (f64) at every point — the worst f32 value is 2.23e-06 and every f64 value is exactly 0.0 |
| numerical suitability | **FAIL** | ordering agreement < 1.0 at the 7800-node point in float32 — **as recorded in the provisional run**, unchanged, and shown by the G2b control to be shared identically by the ALS incumbent |
| practical value | **FAIL** | the rule requires speedup > 1.0 at every non-production point; measured 1.201 / 0.825 / 1.041 / 0.962 / 0.804 / 1.109 — the advantage is not consistent, and at the production point (the graph SiR actually uses today) PyG is 7.3× slower in float32 (0.693) and 38× slower in float64 (0.026) |

**G2 is CLOSED.** PyG reproduces the ALS aggregation semantics to within float32 tolerance and
is numerically identical to the incumbent in its node-state ordering, but it is **not faster**
in any consistent way, and it is dramatically slower on the production graph point. Since the
production path currently feeds the ALS a degenerate 1-node/0-edge graph, the practical-value
FAIL is directly relevant to adoption.

## 5. G3 preregistration (skeleton, to be fixed before any G3 run)

Same safeguard as BrainPy B3: **the quality of the learning mechanism must be separable from
the quality of the graph engine.** Factorial, one shared task, one shared evaluation:

| arm | graph substrate | learning rule |
|---|---|---|
| A | ALS pure-torch `MessagePassingLayer` | local plasticity (Icarus-style eligibility) |
| B | ALS pure-torch `MessagePassingLayer` | gradient learning (BPTT through the layer stack) |
| C | PyG 2.8.1 message passing | gradient learning |
| D | PyG 2.8.1 message passing | local plasticity (STDP-family edge updates) |

Contrasts: `B−A` and `C−D` isolate the learning rule; `C−B` and `D−A` isolate the graph
engine; the interaction is retained as an interpretable result rather than averaged away.
Matching requirements: equivalent task information, matched train/eval exposure, reported
parameter counts per arm, comparable compute budgets, multiple seeds, identical behavioural
evaluation. Supervision accounting is explicit — a gradient win under a different information
channel is **not** reported as a learning-mechanism win. Fidelity of each engine is a
covariate measured in the same run, never an assumption.

### 5.1 G3 implementation status (harness built and smoke-verified)

`prototypes/pyg/b3/` now contains the frozen contract module, its verifier, and the four-arm
runner:

- `contract.py` — frozen constants + arms; digest
  `a039816bae54aebbd0c44b0baaffc707b29355600054fc01389f11e836f88e3c`.
- `verify_contract.py` — recomputes the digest, checks every quoted constant and every arm
  identifier against the documents, and **refuses** on any disagreement (verified: PASS).
- `run_g3.py` — the four arms; refuses on contract mismatch before running; honours the
  machine-load rule.

Both engines are genuine: the ALS arm aggregates through the ALS repo's own
`scatter_aggregate` (read-only import), the PyG arm aggregates through PyG's real
`MessagePassing.propagate` with `aggr='mean'`, and both apply the same per-edge gate. The
ALS-style SSM provides the temporal state in every arm. **In-run fidelity against the NumPy
reference: 3.0e-08 to 6.3e-08 for both engines** — the two engines compute the same
semantics, which is what makes the factorial interpretable.

**Smoke verification (1 seed, 2 epochs) passed for all four arms**: A `als_torch`/local,
B `als_torch`/gradient, C `pyg`/gradient, D `pyg`/local — all four train, all four evaluate,
learning curves recorded, parameter counts recorded, fidelity recorded. Accuracies are at
chance (0.25) at this budget, which is expected for a smoke run and is **not** a result.

### 5.2 Defects found and fixed in the G3 harness (recorded, not hidden)

1. **The gradient arm could not learn.** The first implementation used a zero tensor as the
   loss, so arms B and C received no gradient signal — the learning-rule contrast would have
   been vacuous (all arms at chance, for the wrong reason). Replaced with supervised
   cross-entropy on the response-window readout, backpropagated through the graph → pool →
   SSM → readout stack.
2. **The local rule violated the frozen contract.** The edge gate was a single scalar while
   the contract specifies a **per-edge** gate; the local arm therefore had one trainable
   parameter. Fixed to 32 per-edge gates updated by a genuine three-factor rule
   (pre-synaptic × post-synaptic eligibility × reward).
3. **The PyG arm was not using PyG's aggregation.** An intermediate version computed its own
   `index_add`; replaced with PyG's actual `MessagePassing.propagate` path.
4. **Broadcasting and slicing bugs** in the per-edge gate and in the response-window slice
   (an empty response window on short runs); both caught by the smoke run and fixed.

### 5.3 What G3 still needs

The **real G3 run** (5 seeds × 4 arms × 8 epochs, with the full training budget) has not
been executed: the machine is busy with the V3 experiment, so its timings would be
inadmissible. It is queued for an idle machine. The preregistered thresholds and the frozen
contract are unchanged; no rule is being amended to fit any result.

**Contract amendment v1.0.0 → v1.0.1 (pre-execution).** The budget unit was ambiguous:
`TRAIN_STEPS`/`EVAL_STEPS` were passed by the runner as the **per-trial length**, but a
trial is 500 graph steps, so the real run would have raised an `IndexError` before
producing anything. The units are now defined explicitly (`TRAIN_STEPS = 2000` graph steps
per training epoch = the 4 condition trials; `EVAL_STEPS = 500` graph steps per evaluation
trial) and the number of epochs per seed is a frozen constant (`TRAIN_EPOCHS = 8`). No
threshold, criterion or decision rule changed; the old digest
(`a039816bae54aeb…`) is recorded in the amendment table in the contract document and the
new digest is `915aee58219e74928bad732cd2a4001ff0bc4246d8bd838126623e993d79b8ed`
(verified: verifier PASS, zero constant mismatches).

### 5.4 Two harness bugs found while preparing the real run (both fixed)

1. **The load detector counted the Hermes agent's own gateway.** It counted *every*
   `python.exe` on the host, so it would have reported "a heavy job is running" even on a
   completely idle machine — G2 and G3 would have been permanently INADMISSIBLE and no
   timing verdict could ever have been emitted. Replaced with a shared guard
   (`prototypes/pyg/load_guard.py`) that excludes this process, its ancestors and the
   agent's gateway processes, and that distinguishes an *actively computing* process from
   a sleeping helper by sampling CPU time. A hard gate (`experiment_running`) additionally
   detects the V3 experiment by command line. Verified: with V3 running the guard reports
   `heavy=True` and `v3_running=True`, and it lists exactly the V3 process as a candidate.
2. **Peak memory was recorded as `NaN`** because `resource` does not exist on Windows, and
   `NaN` is not valid JSON. The measurement now falls back to `psutil` and then the Win32
   `GetProcessMemoryInfo` API, and records `null` if it genuinely cannot be measured —
   never `NaN`. Peak memory is part of the learning-cost family, so this is a real metric,
   not decoration.

### 5.5 The queued execution

`prototypes/pyg/queue_gates.py` waits for the V3 experiment process to exit, lets the OS
settle, re-checks the load, and then runs **G2 then G3** in sequence on the idle machine,
writing per-gate logs to `prototypes/results/logs/`. It never starts V3, never modifies
ALS/Icarus/the hybrid prototype and never changes a frozen threshold. If the machine is
still busy when it fires, the gates' own guard records the run inadmissible rather than
emitting a contaminated verdict.

**Executed 2026-11-14 20:30 SAST:** the watcher fired as designed once V3 exited,
confirmed the machine idle, ran G2 (51 s, admissible, §4.7) and then G3 (851 s).

### 5.6 G3 run 1 — INVALID (retained; not a mechanism result)

G3 run 1 was **admissible** (`admissible: true`, 4 arms × 5 seeds = 20 runs) and returned
exactly chance in **every** arm: 0.25 as reported, which was 2/4 correct — the true chance
level for a two-alternative task.

A null across **both** learning rules **and** both engines is a property of the task design,
not a mechanism comparison, so the run was diagnosed rather than reported
(`prototypes/pyg/b3/probe_run1_validity.py`, evidence
`prototypes/results/pyg_G3_run1_validity_probe.json`):

| id | defect | measured value |
|---|---|---|
| **D1** | **temporal horizon** — the delay exceeded the SSM's memory horizon | effective decay 0.900/step; retention over the 200-step delay **7.06e-10**; state trajectory 5.79e-03 (context end) → **1.54e-07** (delay midpoint) → 4.30e-03 (response, stimulus-driven) |
| **D2** | **local arm structurally incapable** — it could not train the decision layer | the local rule moved only 32 per-edge gates, by ~4e-07 (inert); the readout was never updated, while the gradient arm updated all 1410 parameters |
| **D3** | **accuracy denominator** — 4 trials divided by 8 | reported 0.25 where the true chance level over 4 two-alternative trials is **0.50**; every arm scored exactly 2/4 |
| **D4** | **node projection** — both nodes received the same mixed features | the contract's own "context node carries the context channels" wording was false |

D1 alone makes the task unsolvable by **any** mechanism, so run 1 cannot support a
conclusion about either PyG or local plasticity.

### 5.7 Contract amendment v1.0.1 → v1.1.0 (task/harness validity)

The fix is a **contract amendment**, not a threshold relaxation. No acceptance criterion,
seed, arm, contrast, decision rule or reported threshold changed; the amendment makes the
task *solvable* rather than making a criterion easier to pass.

| change | before | after |
|---|---|---|
| delay window | 200 steps (50–250) | **100 steps** (50–150) |
| SSM init decay | 0.9 (retention 7.06e-10) | **0.99** (retention **0.362**) — 0.99 is the ALS SSM's `max_radius`, i.e. the slowest decay the component supports |
| local rule's access | 32 edge gates only (moved ~4e-07), readout frozen | **edge gates + readout** (eligibility × reward, `LOCAL_READOUT_LR = 0.05`) — matching the gradient arm's access to the decision layer |
| evaluation denominator | 8 (for 4 trials) | **`EVAL_TRIALS = 4`**, with `CHANCE_LEVEL = 0.5` an explicit constant |
| node projections | identical mixed features on both nodes | **disjoint**: `CONTEXT_NODE = 0` (context channels), `STIMULUS_NODE = 8` (stimulus channels) |

New digest `9efd30213f76d1b1ff8d4eab77ce19b7b23fd5fa00e9e71a87170ac9860b5ecb`
(verifier PASS, zero constant mismatches, verified before the run).

**Re-probe under v1.1.0 confirms the task is now solvable:** retention 0.362, state
trajectory 5.66e-03 (context end) → 2.05e-03 (delay midpoint, i.e. the context SURVIVES) →
1.92e-02 (response, stimulus-driven); context sensitivity 2.10e-03 / 6.17e-04, roughly 40×
larger than under v1.0.1. Run 1's evidence files are retained and labelled INVALID; result
filenames are now version-qualified (`pyg_G3_factorial_v1_0_1.json`, `pyg_G3_factorial_v1_1_0.json`)
so a later run cannot overwrite an earlier one.

## 6. Numerical-portability safeguards (three categories, as in the BrainPy study)

**A. Local determinism** — same experiment, same outputs; recorded for G1 (PASS).
**B. Cross-platform reproducibility** — CPU only on this host; GPU and other backends
untested and recorded as untested, not assumed.
**C. Scientific equivalence** — compare behavioural conclusions, never raw outputs; preserve
the original thresholds and decision rules; **never substitute PyG outputs into existing
ALS/Icarus receipts**.

## 7. Adoption boundary (unchanged by this study)

| area | decision |
|---|---|
| existing ALS architecture | **no modification** |
| existing Icarus architecture | **no modification** |
| hybrid integration prototype | **no modification** |
| PyG as the ALS graph-encoder engine | approved for **isolated evaluation** (G2/G3) only |
| PyG replacing Icarus's substrate | **not authorised** (PyG has no spiking/plasticity semantics of its own) |
| PyG inside the SiR runtime | **not authorised** |
| combined distributable | **not authorised** |

Licence position: PyG is MIT (no copyleft constraint), unlike BrainPy's GPL-3.0-only — this
removes one of the two legal blockers that applied to BrainPy.

## 8. Artefacts

- `prototypes/pyg/pyg_recon.py` — G0/G1 harness
- `prototypes/pyg/pyg_b2.py` — G2 performance harness (preregistered in §4)
- `prototypes/results/pyg_G0_provenance.json`
- `prototypes/results/pyg_G1_functional.json`
- `prototypes/results/pyg_G2_performance.json` (pending)

## 9. The claim, at its true scope

PyG 2.8.1 installs cleanly on this Windows/CPU host, its core message-passing layers work
without the unavailable compiled extensions, and a documented-style GNN workload is
**cross-process deterministic**. That establishes *functional availability and determinism* —
it does **not** establish that PyG is faster, more expressive, or better for SiR: G2 and G3
are the gates that would decide that, and until they run, PyG's standing is **candidate
graph engine**, not component.
