# RECONNAISSANCE AND INTEGRATION-READINESS ASSESSMENT

**Master Integration Directive v1.0 — deliverable §9**
Issue 1 · Hybrid Integration Prototype · `C:\Users\user\SIR program`

Every statement below is either **VERIFIED** (measured or read directly, with
a citation) or **NOT DETERMINABLE** (and says why). Nothing is inferred
from documentation alone. The measurements were produced by
`prototypes/real_substrate_readiness_probe.py` → `prototypes/results/real_substrate_readiness.json`.

**Neither external repository was modified.** Both were confirmed clean
(`git status --short` → 0 lines) after the audit.

---

## 1. COMPLETE REPOSITORY INVENTORY

### 1.1 The three repositories

| | Hybrid Integration Prototype | Artificial Learning System | Project Icarus |
|---|---|---|---|
| Path | `C:\Users\user\SIR program` | `C:\Users\user\Artificial Learning System\artificial_cns` | `C:\Users\user\fly-cognition` |
| Git HEAD | `286ef63` | `388e452a7552d3d6f976c2ab91650ab45c0900cf` | `7657c5e138249f198d2588d81aeccf22bf91e0fd` |
| HEAD date | 2026-11-06 | 2026-11-05 15:30 | 2026-11-05 07:44 |
| Branch / state | `master` / clean | `main` / clean | `main` / clean |
| Python package | `src/` (in-repo) | `artificial_system` under `src/` | `fly` at repo root |
| Tests | 5 files, **119** test functions | 15 files, **138** test functions | 34 files, **198** test functions |
| Results | 90 JSON under `prototypes/results/` | 55 result directories | 24 result directories |
| Docs | 4 top-level reports + 10 notes | 194 KB `TECHNICAL_REPORT.md` | 31 files under `docs/` |

The ALS and Icarus test counts are **static counts of `test_*` functions**
parsed from the source. Icarus's 198 matches the number asserted in its own
HEAD commit message ("Final: 198/198 tests"), which is corroboration but
not proof the suite passes — I did not run it, because running it would
write `.pytest_cache` into a repository I do not own.

### 1.2 Hybrid Integration Prototype layout

```
SIR program/
├── src/
│   ├── core.py                 GraphData, IntegrationOutput, abstract bases
│   ├── verification.py         16 framework checks
│   ├── strategies/silif_integration.py   SiLIF neuron, GNN layer
│   └── integration/
│       ├── protocols.py        Frames, timing contract, correspondence, validators
│       ├── state.py            SharedStateBus, ledger, consolidation, ownership, arbiter
│       ├── als_icarus_adapter.py      The adapter
│       └── reference_substrates.py    ToyALS / ToyIcarus test doubles
├── tests/            5 files, 119 tests
├── prototypes/       110 experiment scripts + 90 result JSONs
├── configs/  experiments/  logs/  notes/  papers/  results/
├── ds007739-main/    real human connectome (OpenNeuro sub-02/sub-03)
└── HYBRID_ARCHITECTURE_REPORT.md  ALS_ICARUS_ADAPTER.md  AUDIT_REPORT.md
```

### 1.3 Project Icarus layout

`fly/api.py` (499 lines, API v1.0.0) is the stable entry point.
`fly/dynamics/lif.py` (11.9 KB) holds the LIF. `fly/plasticity.py` (10.8 KB)
the Hebbian rule. `fly/training.py` (11.8 KB) the trial driver.
`fly/embodiment/` the sensorimotor loop.

Available substrates (measured):

| snapshot | neurons | edges | use |
|---|---|---|---|
| run-004 | 2,939 | 3,048 | depth-1 closure |
| run-005 | 4,293 | 6,789 | depth-1, bidirectional — used by `benchmarks/stimulus_response` |
| run-006 | 47,889 | 1,278,154 | depth-2 closure — `benchmarks_v2/circuit_propagation` |
| run-007 | 40,290 | 336,245 | GRN-seeded depth-2, NT-signed — `benchmarks_v2/sugar_recruitment` |

**This matters for planning:** Icarus is normally run on a *closed subgraph*
of a few thousand neurons, not the full network. The 40,290-neuron run-007
snapshot is the largest signed one available.

---

## 2. ALS CAPABILITY ASSESSMENT

### 2.1 Core architecture — VERIFIED

`src/artificial_system/models/gnn_ssm.py` L20 `GraphTemporalModel`:

```
graph state at t -> GNN -> pooling -> z_t -> SSM -> temporal state -> readout head
```

- `encode(graph) -> (pooled [B,H], node_embeddings [N,H])` — L42
- `step(graph, state=None, return_aux=False) -> (logits, new_state, aux)` — L60
- `forward(graph_sequence, initial_state=None, ...) -> (logits, final_state, aux_list)` — L80
- `build_model(config, node_feature_dim, edge_feature_dim, num_actions, num_nodes)` — L97

Measured by direct execution: `step` returns logits `[1, 2]`, state a
`torch.float32` tensor `[1, 16]`, `aux` keys `['hidden', 'node_embeddings',
'pooled', 'state']`, node embeddings `[6, 16]`.

### 2.2 GNN — VERIFIED

`models/gnn.py` L46 `MessagePassingLayer`:
`h_i^(l+1) = UPDATE(h_i^l, AGGREGATE_j(MESSAGE(h_i^l, h_j^l, e_ij)))`.
`lin_message`, optional `lin_edge` (no bias), `lin_update` over `cat([h, agg])`.
Aggregations: `mean | sum | max` (L20 `scatter_aggregate`).
`GraphEncoder` L82: `input_proj` → L layers, each `LayerNorm → ReLU → Dropout`
with residual; `node_mask` silences nodes and keeps them silent through depth.

**Node identity is preserved** — the encoder returns `[N, H]` per-node
embeddings, and pooling happens *after*. This is the property the adapter
needs, and it is present.

### 2.3 SSM — VERIFIED

`models/ssm.py` `StateSpaceModel`: `s_t = f(A s_{t-1} + B z_t)`, `y_t = C s_t + D z_t`.
- Diagonal (default): `A_raw` parameter, `effective_decay = max_radius * tanh(A_raw/2)`,
  so the spectral radius is constrained ≤ `max_radius` (0.99) by construction.
- Dense: `A_matrix`, power-iteration spectral-norm rescaling (5 iterations).
- `init_decay` default 0.9; nonlinearity `tanh` (also none/identity/relu/gelu).
- `initial_state(batch_size, device, dtype) -> zeros [B, state_dim]`.
- `reset_state(state, mask=None)` — full or partial reset.
- `B`/`C`/`D` are `nn.Linear`.

**Memory horizon**: the SSM's decay is `max_radius * tanh(A_raw/2)` per step
with `max_radius ≤ 0.99`. That is the ALS's long-horizon mechanism.

### 2.4 Learning mechanisms — VERIFIED

`training/trainer.py` `Trainer`: **episodic BPTT**. Per episode: `env.reset(batch)`,
`state = model.initial_state(batch)`, then `sequence_length` (default 32) steps of
`model.step`, losses accumulated, **one** optimizer step at episode end
(`loss.backward(); optimizer.step()`). `classification_loss` with
`IGNORE_INDEX`; optional `grad_clip`. The optimizer is supplied by the caller.

No local plasticity in the ALS. Learning ownership is entirely global/BPTT.

### 2.5 State representations — VERIFIED

One differentiable tensor: `[B, state_dim]`, `float32`. `TransformerTemporal`
additionally keeps a `_cache` list (a side-channel, not part of the returned
state — a friction point for external drivers).

### 2.6 Input/output contract — VERIFIED

`data/schema.py` `GraphData`: `node_features [N,F]`, `edge_index [2,E]` (long),
`edge_features [E,Fe] | None`, `node_mask [N] | None`, `batch [N] | None`,
`num_graphs: int = 1`, `metadata: dict`. Has `.validate()` and `.to(device)`.

**`metadata` is documented as "Free-form dictionary (kept out of the tensor
interface)" and is never read by the model.** This is the single most
important fact for integration — see §6.

### 2.7 Execution lifecycle — VERIFIED

Environment-driven. One *episode* = `sequence_length` steps. The ALS advances
one step per environment step; there is no sub-timestep clock. `dt` is not an
attribute of the model — time is implicit in the step index.

### 2.8 Memory mechanisms — VERIFIED

The SSM state is the memory. Evaluation modules exist for it:
`evaluation/memory_curve.py` (memory-retention curve), `retention.py`
(retention experiment), `state_content.py` ("what does the SSM state carry?"),
`readout_geometry.py`, `reversal.py`, `acquisition.py`, `generalization.py`,
`size_sweep.py`, `perturbations.py`, `statistics.py` (multi-seed), `metrics.py`.

### 2.9 Tests and benchmarks — VERIFIED

15 test files / 138 test functions covering GNN, SSM, GNN+SSM, graph schema
and tasks, environment, metrics, perturbations, readout diagnostics and
geometry, size sweep, state content, curriculum study, coupling rescue,
training smoke.

---

## 3. PROJECT ICARUS CAPABILITY ASSESSMENT

### 3.1 Connectome-derived architecture — VERIFIED

neuPrint Male CNS (`male-cns:v0.9` / `v1.0`), snapshot `run-007`, 40,290
neurons / 336,245 signed edges. `fly/data/loader.py` builds closed subgraphs
with a `depth` parameter (1 = legacy). `fly/neurons/models.py`
`NeuronRecord(root_id, cell_type, neurotransmitter, region, instance)`.

### 3.2 LIF neural dynamics — VERIFIED

`fly/dynamics/lif.py`. Equations traced to the Shiu reference implementation
(`data/raw/reference/shiu_model.py`, fetched 2026-09-23):

```
dv/dt = (v0 - v + g)/tau_mbr      dg/dt = -g/tau
threshold: v > v_th              reset: v = v_rst; g = 0
synapse: on_pre g += w, delay = t_dly
```

Parameters (`LIFParams`, frozen dataclass): `v0=-52.0`, `v_reset=-52.0`,
`v_thresh=-45.0`, `tau_mbr=20.0 ms`, `tau_syn=5.0 ms`, `t_refractory=2.2 ms`,
`t_delay=1.8 ms`, `w_syn=0.275 mV`, `r_poisson=150 Hz`, `f_poisson=250.0`,
`dt_ms=0.1`.

**Not naive Euler.** The coupled linear update is the *closed-form* solution
of `x' = A x`, i.e. Brian2's `method='linear'` equivalent. The event schedule
is explicitly ordered and documented: refractory mask → exact coupled update →
threshold check → synaptic kick delivery → Poisson kicks → reset + schedule
delayed kicks. Measured reference semantics are encoded as comments (a kick
landing on a refractory target is dropped; a Poisson event drawn in a step
where the neuron already spiked is destroyed by the reset).

`simulate_lif(...) -> LIFRun` with `node_ids`, `spike_times: dict[int, list[float]]`,
`v_final_mV`, `n_spikes`, `duration_ms`. **It is a whole-trial function.** It
has no per-timestep state argument; only `init_v_mV` can be seeded.

### 3.3 Synaptic mechanisms — VERIFIED

`fly/synapses/models.py` `Synapse(source, target, weight_or_count, roi)`.
Transmission: on a spike, the row of the sparse CSR matrix is read, the
per-edge kick is `count * w_syn`, and it is scheduled into a delay ring buffer
at `(step + delay_steps) % ring_len`.

### 3.4 Plasticity — VERIFIED, AND IT IS **APPLIED**

`fly/plasticity.py` `HebbianRule`. I checked specifically for the
computed-but-never-applied defect that has bitten this programme before.

- `observe(pre, post, weight)` / `observe_rate_pair(pre, post, weight, x_hz, y_hz)`
  accumulate into `self._pending`.
- `apply(weight) -> csr_matrix` folds the deltas in and **returns a new
  matrix**; the input is never mutated.
- **The write happens**: `fly/api.py` L391, inside `run_trial`:
  `self.matrix = self.learning.rule.apply(self.matrix).tocsr()`.

So the real Icarus's plasticity is genuinely applied. Three named signed-weight
semantics (D3): `V_MAG` (default — grows |w|, preserves sign), `V_SIGNED`
(adds to the signed value, may cross zero), `V_CLIP` (adds but freezes at the
zero crossing). Updates apply to **existing structural edges only** — no edge
creation. `PlasticityGuard` enforces pre-registered limits:
`max_spikes_per_trial=150_000`, `spontaneous_rate_hz=5.0`,
`inh_weight_drift_frac=0.20`.

### 3.5 Learning mechanisms — VERIFIED

`LearningController` — **disarmed by default**; `arm(config)`, `disarm()`,
`config_hash()`. Default config `PlasticityConfig(eta=1e-4, V_CLIP, w_max=766)`.
`TrainingRun` (`fly/training.py`) = a sequence of trials under one config:
build schedule → simulate on the current matrix → observe coincidences →
apply rule → checkpoint the full run state.

Learning ownership is **local** (rate-form Hebbian on cue → 1-hop targets),
the opposite paradigm to the ALS's BPTT. This is the ownership split the
adapter's `UpdateArbiter` was built to arbitrate.

### 3.6 Neural state representations — VERIFIED

No tensor state. `FlySubstrate.export_state()` → JSON-safe dict with the
matrix as COO triplets, node ids, dataclasses as plain dicts, learning config,
phase, trial index, weight hash. `import_state` validates `schema_version` and
the weight hash (tampered weights raise `SchemaError`). Import/export is
lossless at the weight-hash level.

### 3.7 Input/output contract — VERIFIED

**Input** — `InputEvent(schema_version=1, duration_ms, seed, ports, body)`.
`StimulusPort(name, body_ids, rate_hz, slot∈{1,2,3}, role∈{cue,drive,gate})`.
`BodyInput(cue_on, sugar_present, bitter_present)`.

**Output** — `Observation(schema_version=1, seed, duration_ms,
spike_counts{body_id:int}, rates_hz{body_id:Hz}, n_spikes, trial_index,
weight_hash, body|None)`.

**`Observation.spike_counts` is a dict of Python ints — a trial-level
summary, not a per-timestep spike tensor.** Measured: output type `dict`,
`is_torch_tensor: false`.

**Lifecycle** — `Phase`: `CREATED → INITIALIZED → RUNNING ⇄ PAUSED →
SHUTDOWN`. `initialize()` snapshots the pristine matrix. `reset()` restores it
**and returns the phase to `INITIALIZED`**, so a driver must `resume()` again
after every reset — a real trap I hit in the probe.

`step(event)` — pure simulation, never learns.
`run_trial(event)` — learns when the controller is armed, then checks the
stability guard (a fired guard raises `LifecycleError`).

### 3.8 Execution lifecycle — VERIFIED

A *trial* is one `simulate_lif` call over `duration_ms`. Poisson stimulation
is the only input channel. Embodiment: `BodyGraph`/`BodyState`, readout
`MN9_L = 10331` (proboscis extension), sugar/bitter sensors.

### 3.9 Tests and benchmarks — VERIFIED

34 test files / 198 test functions, including `test_lif.py`,
`test_lif_stim3.py`, `test_plasticity.py`, `test_training.py`,
`test_embodiment.py`, `test_api.py` (contract tests), `test_decay_rule.py`,
`test_l3d_contract_guards.py`, `test_two_population_drive.py`,
`test_delayed_drive.py`, `test_trialspec_gate.py`, `test_provenance.py`.

Benchmarks: `benchmarks/{spontaneous, stimulus_response, sensorimotor,
behaviour, firing_rates, stimulation, circuit_propagation}` and
`benchmarks_v2/{circuit_propagation, spontaneous, stimulus_response,
sugar_recruitment}`.

**`benchmarks/circuit_propagation/INVALIDATED.md` — the v1 circuit-propagation
result is INVALID as a biological claim.** The run-005 subgraph was built with
1-hop closure, so "propagation stops at hop 2" was a *structural zero*, a
construction artifact. The original files are preserved unmodified as the
record of the invalid measurement. v2 re-runs it on the run-006 depth-2
closure. **Any claim Icarus makes about multi-hop propagation must cite
`benchmarks_v2`, not `benchmarks/`.**

---

## 4. HYBRID INTEGRATION PROTOTYPE ASSESSMENT

### 4.1 What already exists — VERIFIED

The integration layer is built and tested. It is **modular**: it depends on
`typing.Protocol` contracts, never on either repository's internals.

| module | lines | responsibility |
|---|---|---|
| `src/integration/protocols.py` | 643 | `ALSFrame`, `IcarusFrame`, `SharedSignal`, `TimingContract`, `CorrespondenceContract`, `AdapterConfig`, runtime validators |
| `src/integration/state.py` | 510 | `SharedStateBus` (one-way, transient vs persistent), `MemoryLedger`, `ConsolidationPolicy`, `OwnershipRegistry`, `UpdateArbiter` |
| `src/integration/als_icarus_adapter.py` | 650 | `DriveEncoder`, `ActivityEncoder`, `ALSICarusAdapter` |
| `src/integration/reference_substrates.py` | 174 | `ToyALS`, `ToyIcarus` — **test doubles, not the real systems** |

119 tests across 5 files, all passing.

### 4.2 The mechanism the prototype rests on — VERIFIED

The prototype's own ablation (Stage 21.7) established **why** the integration
helps, with controls rather than assertion:

| arm | held-out | train | seeds above baseline |
|---|---|---|---|
| ALS alone | 0.5072 ± 0.0498 | 0.5556 | 2/12 |
| Icarus alone | 0.5348 ± 0.0220 | 0.5472 | 0/12 |
| **reverse only** | **0.8205 ± 0.2130** | 0.8113 | **5/6** |
| **bidirectional** | **0.8205 ± 0.2130** | 0.8113 | **5/6** |
| *control:* reverse, low leak | 0.5303 ± 0.0389 | 0.5494 | 1/6 |
| *control:* reverse, no trace field | 0.8258 ± 0.2077 | 0.7994 | 5/6 |
| *control:* ALS alone, long memory | 0.6515 ± 0.1018 | 0.7174 | 7/12 |

`bidirectional − als_alone = +0.3129 ± 0.2264 (5W/0L/1T), CI excludes zero`
`bidirectional − icarus_alone = +0.2977 ± 0.1949 (5W/0L/1T), CI excludes zero`

**The mechanism is the spiking substrate's long-horizon state** — shortening
its horizon kills the benefit (+0.2902 ± 0.1948, significant); removing the
explicit `trace` field does not (−0.0053, not significant); giving the ALS the
same forgetting factor does not recover it (+0.2295, 5W/1L).

### 4.3 The finding that governs everything below

**Every one of those numbers was measured on `ToyALS` and `ToyIcarus`.**
They establish that the architecture *can* produce a significant benefit and
that the mechanism is the memory horizon. They establish **nothing** about the
real ALS or the real Icarus.

The directive's §3 says "Do not assume that an interface or capability exists
without verifying it." Applying that to the prototype's own headline: the
prototype's headline is currently a claim about **test doubles**.

---

## 5. ARCHITECTURAL COMPATIBILITY MATRIX

Every cell is **VERIFIED by execution**, not by reading. The ALS row was
measured by wrapping the real `GraphTemporalModel` in a 30-line shim and
running the prototype's own `validate_als_substrate` against it.

| dimension | ALS | Icarus | verdict |
|---|---|---|---|
| framework | torch 2.15 (CPU) | numpy 2.4 / scipy | **incompatible for autograd** |
| step granularity | one step per call, state in → state out | one **trial** per call | **incompatible** |
| state across calls | yes — `[B, state_dim]` float32, differentiable | **no** — see §6.2 | **BLOCKER** |
| input | `GraphData [N,F]` | `InputEvent` + ≤3 population **rates** | **incompatible** |
| drive semantics | continuous per-node features | Poisson population rate, shared per slot | **incompatible** |
| output | `logits` + `node_embeddings [N,H]` + state | `Observation`: spike **counts** per body id | **incompatible** |
| output granularity | per-timestep | trial-level aggregate | **incompatible** |
| external activity input port | **absent** — `metadata` never read | n/a | **BLOCKER (ALS)** |
| learnable parameters | torch `nn.Parameter`s | sparse CSR matrix (numpy) | incompatible — different owners |
| learning paradigm | global BPTT | local Hebbian | different — **the arbiter handles this** |
| node/neuron identity | preserved (`[N,H]`) | body ids only; no per-neuron tensor out | partial |
| determinism | seeded torch | `np.random.default_rng(seed)` per call | compatible |
| device | CPU/GPU tensor | CPU numpy only | adapter must copy |

### 5.1 What PASSES

The ALS side works behind a shim. Measured:

- `validate_als_substrate` → `{'valid': True, 'dt': 1.0, 'inferred_input_width': 8, 'shape_probe_run': True, 'probed_on_copy': True}`
- the full `ALSICarusAdapter.step` runs end to end: drive `[1, 10]`,
  activity per node `[1, 10, 8]`, shared signals `['als_context', 'icarus_activity']`
- **gradients reach all 21 real ALS parameters** (non-zero grad on
  `graph_encoder.input_proj.weight`, `graph_encoder.layers.0.lin_message.weight`, …)
- the loss is finite (0.8186)

So: **the ALS can be driven by the existing adapter today**, once two schema
adaptations are made (§6.1).

---

## 6. REPRESENTATION COMPATIBILITY ANALYSIS

### 6.1 Two ALS-side schema differences — VERIFIED, both handled in the shim

1. **`num_graphs`.** The ALS's `GraphData` carries `num_graphs`; the
   prototype's `GraphData` does **not** (its fields are `node_features`,
   `edge_index`, `edge_features`, `node_mask`, `batch`, `metadata`).
   Adaptation: default it.

2. **Node-feature rank.** The adapter's contract probes with `[B, N, F]`
   (batched). The ALS declares `node_features: Float tensor [N, F_node]` —
   a *single* graph, with a `batch` vector for disjoint-union batching.
   A batched `[B,N,F]` input must be flattened to `[B*N, F]` with the batch
   vector rebuilt, or the ALS's own validation and LayerNorm-batched message
   passing break.

Neither requires changing the ALS. Both are the kind of thing that must be
handled by an adapter rather than assumed away — and both were found by
running the code, not by reading it.

### 6.2 The Icarus state-carry failure — VERIFIED, and it is the central blocker

The integration's mechanism is a **long memory horizon**. For that to cross an
adapter step, the substrate's state must survive being driven in bins.

**Measured:** one `simulate_lif` call of 10 ms → **3 spikes**. The same trial
as two calls of 5 ms → **6 spikes**. Different.

Cause, read from `fly/dynamics/lif.py`: the synaptic conductance `g`, the
refractory history (`last_spike`), and the pending-kick ring buffer are
**internal to one call**. The only state that can be seeded across calls is
`init_v_mV` — the membrane potential. Seeding `v` but not `g` is not a
partial state carry; it is a *different system*.

**Consequence:** with the real Icarus as it stands, driving it in bins does
not reproduce the continuous trajectory, so **the memory horizon cannot cross
an adapter step** — which is precisely the mechanism the entire integration
rests on. The prototype's `TimingContract`, which already handles
ALS-faster / ALS-slower clock ratios and reduces accumulated drives at bin
boundaries, is correct machinery for a substrate that *can* be driven in bins.

### 6.3 The drive channel cannot carry the adapter's drive — VERIFIED

The adapter's `DriveEncoder` produces a current tensor `[B, M]` — one value
per Icarus neuron. The real Icarus's input is
`StimulusPort(name, body_ids, rate_hz, slot∈{1,2,3}, role)`:
`fly/api.py` `_run` does `by_slot[p.slot].extend(p.body_ids)` and then
`rate[p.slot] = p.rate_hz`. Every body id in a slot shares **one** rate, and
a later port in the same slot **overwrites** an earlier one.

Measured: two ports in slot 1 with rates 10 Hz and 1000 Hz → 7 spikes, 2
counted neurons (the last rate won). Two ports in slots 1 and 2 → independent
(2 spikes).

**The real Icarus therefore accepts at most three independent population
rates.** A per-neuron current vector cannot be expressed without either
extending the Icarus input schema or quantising it in the adapter.

### 6.4 The ALS has no external activity input port — VERIFIED, and it is silent

The adapter hands Icarus activity to the ALS by putting it in
`graph.metadata['icarus_activity']` — deliberately, so the ALS's own features
are untouched and the ALS chooses whether to use it.

**The real ALS never reads `metadata`.** `grep -rn "metadata" src/` finds it
only in data loaders, perturbation helpers and the schema definition;
`GraphEncoder.forward` reads `node_features`, `edge_index`, `edge_features`,
`node_mask`, `batch` — and nothing else. `grep -rn "icarus_activity"` over the
ALS returns **nothing**. The field is documented as "kept out of the tensor
interface".

**Measured consequence:** with the real ALS behind the shim, **0 of the
adapter's own codec parameters receive a non-zero gradient.** The
`ActivityEncoder`'s output goes into a dict the ALS ignores. The reverse
channel is *inert* against the real ALS.

This is precisely the case the directive anticipates: "Do not assume that an
interface or capability exists without verifying it." The prototype's
`ToyALS` *does* read that metadata key (`reference_substrates.py` L70) — so
the prototype's own tests could never have caught this.

### 6.5 No autograd edge across the ALS → Icarus boundary — VERIFIED

Measured: `Observation.spike_counts` is a `dict` of Python ints;
`is_torch_tensor: false`. ALS is torch; Icarus is numpy/scipy. Any gradient
flowing through the reverse channel must therefore come either from the
adapter's own learned projections, or from a torch re-implementation of the
substrate — never from Icarus itself.

This is not necessarily fatal: the prototype already separates *learning
ownership* (ALS global BPTT vs Icarus local Hebbian) and routes them through
`OwnershipRegistry` + `UpdateArbiter`. But it means the reverse channel is a
**one-way information channel**, not a differentiable one, and the experiment
design must reflect that.

---

## 7. INTEGRATION DEPENDENCY MAP

```
                     HYBRID INTEGRATION PROTOTYPE  (owned here)
                                     |
        +----------------+-----------+-----------+----------------+
        |                |                       |                |
   ALS ADAPTER      ICARUS ADAPTER        SHARED STATE        BENCHMARKS
   (DriveEncoder,   (ActivityEncoder,      (Bus, Ledger,      (held-out
    ActivityEncoder)  correspondence)      Consolidation)      protocol,
        |                |                   Ownership,         majority
        |                |                   UpdateArbiter)     baseline)
        |                |                       |
   +----+----+      +----+----+                  |
   |  ALS    |      | ICARUS  |                  |
   | (real)  |      | (real)  |                  |
   +---------+      +---------+                  |
                                                   |
   REQUIRED CHANGES (not yet available):
     ALS  : an external activity input port  ->  REQ-ALS-1
     Icarus: state-in / state-out substrate   ->  REQ-ICA-1
     Icarus: per-neuron drive channel         ->  REQ-ICA-2
     Icarus: per-timestep spike output        ->  REQ-ICA-3
```

Dependencies, in the order they bind:

1. **ALS activity port (REQ-ALS-1)** — blocks the reverse channel entirely.
   Without it the integration is one-way (ALS → Icarus only).
2. **Icarus state carry (REQ-ICA-1)** — blocks the *mechanism*. Without it
   there is no long-horizon state to share, so the thing that produced the
   +0.31 effect cannot exist.
3. **Icarus drive channel (REQ-ICA-2)** — blocks differentiated drive.
   Without it only 3 population rates are available.
4. **Icarus per-timestep output (REQ-ICA-3)** — blocks fine-grained
   inter-system timing; trial-level counts are workable but coarse.

Items 2–4 all sit in the Icarus repository, which is owned by another agent.
Item 1 sits in the ALS repository, likewise owned by another agent. **None
requires a change to the Hybrid Prototype's architecture** — the adapter is
already the right shape. They require *contract surface*, not redesign.

---

## 8. PROPOSED INTEGRATION ARCHITECTURE

The existing architecture is sound and should be kept. It is modular, owns
neither repository's internals, and already arbitrates learning ownership.
Three options, in increasing order of what they require from the other teams.

### Option A — Trial-granular integration (no changes required in Icarus)

One ALS episode ↔ one Icarus trial.

```
ALS episode ──► context/drive signal ──► quantise to ≤3 population rates
                                            ──► Icarus trial (one call)
                                            ◄── Observation: spike counts
        ◄───── context feature appended to the ALS's next graph
```

- **Needs:** REQ-ALS-1 only.
- **Doesn't need:** state carry, per-neuron drive, per-timestep output.
- **Costs:** the ALS's read of Icarus is trial-level and coarse (counts, not
  a tensor); the memory-horizon mechanism is *partially* available, because
  within one trial the Icarus does hold a long horizon — the horizon simply
  cannot be *addressed* mid-trial by the ALS.
- **Honest assessment:** this is the cheapest real integration, and it is
  still a real integration — but it does not test the mechanism the prototype
  claims.

### Option B — Bin-level integration (needs REQ-ICA-1 and REQ-ICA-2)

The prototype's existing `TimingContract` machinery, used as designed: the
ALS advances at its own rate, Icarus advances in its own bins, accumulated
drives are reduced at bin boundaries.

- **Needs:** REQ-ALS-1, REQ-ICA-1 (state carry), REQ-ICA-2 (drive).
- **This is the architecture the prototype was actually built for**, and the
  one whose mechanism claim (+0.31, long-horizon state) is testable.
- **Cost:** the Icarus agent must add a stateful stepping API without
  changing the frozen `simulate_lif` semantics. The right shape is an
  *additive* API — `step(dt_ms, drive, state) -> (spikes, state)` — beside
  the existing function, exactly as `fly/api.py` was itself added additively
  beside the frozen harnesses.

### Option C — Dual-rate hybrid (needs REQ-ALS-1, REQ-ICA-1, REQ-ICA-3)

ALS steps fast, Icarus runs slow trials; a boundary accumulator bridges them.
This is Option B with a slower Icarus clock and therefore a lower REQ-ICA-2
burden (the drive only needs to be sampled, not varied per bin).

**Recommendation: build A first as a scientific pilot, then B.**
Option A is executable with one requirement on the ALS team and gives a real
measurement on real substrates within one phase. Option B is the architecture
that can actually test the memory-horizon mechanism, and it is what the
directive's "produce measurable capabilities beyond independent operation"
ultimately requires. Do not build C until B has produced a number.

---

## 9. INITIAL EXPERIMENTAL PROGRAMME

The directive's seven experiments, mapped against what already exists.
**Status is stated honestly: what has been run, and on what.**

| # | directive experiment | artefact | status |
|---|---|---|---|
| 1 | independent baselines | `ablation_als_icarus_integration.py` | **DONE — on test doubles.** ALS-alone 0.5072±0.0498 (n=12), Icarus-alone 0.5348±0.0220 (n=12) |
| 2 | interface interoperability | 119 tests + `real_substrate_readiness_probe.py` | **DONE at the contract level; ALS verified against the real model, Icarus blocked by §6.2–6.4** |
| 3 | state exchange | `SharedStateBus`, `MemoryLedger`, `ConsolidationPolicy` | **DONE — 30 adapter tests + 30 stress tests** |
| 4 | coordinated computation | 9-arm ablation, protocol v2 | **DONE — on test doubles.** +0.3129 ± 0.2264 vs ALS-alone, +0.2977 ± 0.1949 vs Icarus-alone |
| 5 | hybrid learning | `OwnershipRegistry`, `UpdateArbiter` | **PARTIAL.** The arbitration is built and tested; the real Icarus's Hebbian rule is verified to be applied. **No run has yet driven ALS-BPTT and Icarus-Hebbian together.** |
| 6 | hybrid memory | consolidation policy | **DONE — null on the toy task** (6/6 exact ties). Not a claim about consolidation in general. |
| 7 | integrated execution | `ALSICarusAdapter.step` | **DONE — on test doubles** |

**The programme's real content is that every positive result is on test
doubles.** The recommended order:

- **E0 (do this first, needs no external change).** Re-run Experiments 1, 4
  and 7 with the **real ALS** behind the shim and the **real Icarus** in
  Option A (trial-granular) mode. Question: does the real ALS + real Icarus
  produce *any* measurable difference over the real ALS alone? This is
  executable today with REQ-ALS-1 outstanding, and it is a genuine test.
- **E1.** With REQ-ALS-1 delivered: enable the reverse channel and measure
  the ALS's dependence on Icarus activity. Ablate it (activity off / on /
  shuffled) — a shuffled-activity arm is the control that distinguishes
  "Icarus carries information" from "Icarus carries a useful signal".
- **E2.** With REQ-ICA-1 delivered: the bin-level experiment, and the
  decisive mechanism test — repeat the prototype's own `lowleak` control on
  the real substrate. If shortening the real Icarus's horizon does not kill
  the benefit, the prototype's mechanism claim does not transfer.
- **E3.** Experiment 5 proper: ALS BPTT + Icarus Hebbian on the same task,
  measuring learning efficiency, retention, stability and interference.

**Rules that apply to every one of these**, carried forward from the
programme's own history:
- compare against the **majority-class baseline of the exact test split**,
  never 0.5;
- gate every task on **identifiability** before training on it;
- report **per-seed values** and the **paired difference with its CI**, not
  two point estimates;
- select on validation, evaluate test once;
- state the seed count and the CI width in the same sentence as the effect.

---

## 10. INTEGRATION IMPLEMENTATION ROADMAP

| phase | work | exit criterion | blocked on |
|---|---|---|---|
| **P0** (done) | Reconnaissance of all three repos; real-substrate readiness probe | this document; probe re-runnable; external repos untouched | — |
| **P1** | ALS shim promoted to a supported adapter (`src/integration/als_real.py`); ALS tests run against the real model | `validate_als_substrate` passes on the real ALS; gradient reaches real ALS params; no `ToyALS` in the ALS-side path | REQ-ALS-1 for the reverse channel; ALS agent's sign-off on the shim |
| **P2** | Icarus Option-A adapter: trial-granular, rate-quantised drive, counts read back as a context feature | a real ALS episode drives a real Icarus trial and its Observation reaches the ALS; reproducibility script runs end to end | Icarus agent's sign-off on the trial-granular reading of `Observation` |
| **P3** | Experiment E0 on real substrates, held-out protocol | a number with a CI, against the majority baseline, for ALS-alone vs ALS+Icarus | P2 |
| **P4** | REQ-ALS-1 delivered → enable the reverse channel; Experiment E1 with the shuffled-activity control | a number showing whether the ALS's performance depends on Icarus activity, with a CI | ALS agent |
| **P5** | REQ-ICA-1/2 delivered → bin-level adapter; Experiment E2 with the low-leak control on the real substrate | a number showing whether the memory-horizon mechanism transfers | Icarus agent |
| **P6** | Experiment E3: hybrid learning (ALS BPTT + Icarus Hebbian) | learning efficiency / retention / stability / interference, each measured | P5 |

Each phase ends with a changelog entry, a compatibility-register update, and
a regression test. Nothing is claimed operational without a passing test.

---

## 11. IDENTIFIED TECHNICAL RISKS

| # | risk | severity | evidence | mitigation |
|---|---|---|---|---|
| R1 | **The prototype's headline result is about test doubles.** A reader could reasonably take "+0.31 from the hybrid" as a claim about ALS and Icarus. | **Critical** | `reference_substrates.py` is the only substrate used in the ablation | State the scope in the report title and the first line of every table; P3 replaces it with real-substrate numbers |
| R2 | **The memory-horizon mechanism may not transfer.** It was established on `ToyIcarus`; the real substrate has different dynamics (exact coupled LIF, refractory, delays). | **Critical** | toy control vs real dynamics differ structurally | E2 repeats the `lowleak` control on the real substrate; a null there falsifies the transfer |
| R3 | **The reverse channel is inert against the real ALS** — activity is delivered into `metadata`, which the ALS never reads. | **Critical** | `grep icarus_activity` over ALS → nothing; 0 codec params receive gradient | REQ-ALS-1; until then, do not claim a two-way integration |
| R4 | **The real Icarus cannot be driven in bins** — `g`, refractory history and the kick ring buffer are internal to one call. | **Critical** | 10 ms in one call → 3 spikes; two 5 ms calls → 6 spikes | REQ-ICA-1; Option A as an interim |
| R5 | **No autograd edge across ALS → Icarus.** | High | `Observation.spike_counts` is a `dict` of ints | Design the experiments around one-way information flow + local Hebbian on the Icarus side |
| R6 | **Only 3 independent drive channels reach Icarus.** | High | `_run`: `rate[p.slot] = p.rate_hz` — later ports overwrite | REQ-ICA-2, or an explicit lossy quantisation whose cost is *measured*, not assumed |
| R7 | **Scale.** run-007 is 40,290 neurons; the ALS's graph is tens of nodes. The correspondence matrix is `[N, M]` and the ALS→Icarus mapping is anatomically meaningless at this scale. | High | measured sizes | Use the closed subgraphs (run-004: 2,939 / run-005: 4,293) and an anatomical correspondence, not an identity fallback |
| R8 | **The ALS's `TransformerTemporal` keeps a `_cache` list** outside the returned state — an external driver that resets state would silently keep the cache. | Medium | `models/ssm.py` `TransformerTemporal.step` | Do not use `TransformerTemporal` as the integration substrate; document the trap |
| R9 | **`FlySubstrate.reset()` returns the phase to `INITIALIZED`** — a driver that resets and forgets to `resume()` gets `LifecycleError`. | Medium | hit during this probe | Wrapper handles the phase machine; add a test |
| R10 | **A stale benchmark could be cited.** `benchmarks/circuit_propagation` is INVALIDATED (structural zero from 1-hop closure). | Medium | `INVALIDATED.md` | Cite only `benchmarks_v2` for propagation claims; the prototype must not import the v1 result |
| R11 | **Python environment collision.** The Hermes `PYTHONPATH` injects a 3.14 numpy into the 3.11 venv, breaking any probe that imports numpy/torch. | Low (environmental) | `ImportError: _multiarray_umath` | Every probe and reproduction script clears `PYTHONPATH`/`PYTHONHOME`; documented in the runbook |
| R12 | **Two different learning paradigms with one shared weight surface.** ALS BPTT and Icarus Hebbian both want to change things; a conflict would silently corrupt one. | Low | `OwnershipRegistry` already exists to prevent this | Keep the registry; the existing "local update cannot touch a global parameter" test is the guard |

---

## 12. REUSE vs NEW DEVELOPMENT

**Reusable as-is (no changes needed):**
- The whole `src/integration/` layer — protocols, frames, timing contract,
  correspondence contract, shared-state bus, ledger, consolidation policy,
  ownership registry, update arbiter.
- `DriveEncoder` / `ActivityEncoder` — the per-node, never-pooled design is
  exactly right for the real ALS, whose encoder already preserves node identity.
- The held-out protocol, the majority-class baseline discipline, the
  identifiability gate, the equivalence test, the mutation harness.
- The nine-arm ablation and its merger — reusable verbatim once the
  substrates are swapped in.
- The ALS shim's two schema adaptations (§6.1) — small, verified.

**Needs new development in the Hybrid Prototype:**
- `src/integration/als_real.py` — the promoted ALS shim.
- `src/integration/icarus_real.py` — the Icarus adapter (Option A now,
  Option B after REQ-ICA-1).
- A rate-quantisation stage for the ALS→Icarus drive, with its loss measured.
- Reproduction scripts for E0–E3.

**Needs new development in the other repositories (requirements
documented separately, not implemented here):**
- REQ-ALS-1 — an external activity input port on the ALS.
- REQ-ICA-1 — a stateful stepping API on Icarus.
- REQ-ICA-2 — a per-neuron drive channel on Icarus.
- REQ-ICA-3 — a per-timestep spike output on Icarus.

---

## 13. WHAT WAS NOT DETERMINED

- **Whether the ALS and Icarus test suites currently pass.** Counted
  statically (138 and 198 test functions) but not executed — running them
  would write caches into repositories I do not own.
- **Whether the ALS's `Trainer` is used with which optimizer in the
  production configs.** The optimizer is injected by the caller; the call
  sites were not traced exhaustively.
- **How the real ALS's own `experiments/runner.py` composes environments.**
  The trainer, model, and schema were read; the 40 KB runner was not.
- **Whether the ALS has any existing external-input convention** beyond
  `metadata`. The grep found none; an exhaustive audit of the runner was not
  performed.
- **The Icarus `validation/` directory** contains no `test_*` functions; its
  contents (numerical, reference, structural) were not read.

---

*Produced by `prototypes/real_substrate_readiness_probe.py`. Every measurement
in this document is reproducible with that script. Neither external repository
was modified: both verified clean afterwards.*
