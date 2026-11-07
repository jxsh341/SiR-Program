# INTEGRATION COMPATIBILITY REGISTER

Maintained per the Master Integration Directive §8. Records what the
Hybrid Integration Prototype has **verified** against each external
repository, with the evidence and the date. A row is only marked PASS on
measured evidence.

**Rule:** this register records compatibility, not intent. A requirement
that has been requested but not delivered is `REQUESTED`, never `PASS`.

---

## Repository identity (verified 2026-11-06)

| repo | path | HEAD | branch | state |
|---|---|---|---|---|
| Hybrid Integration Prototype | `C:\Users\user\SIR program` | `286ef63` | master | clean |
| Artificial Learning System | `C:\Users\user\Artificial Learning System\artificial_cns` | `388e452` | main | clean — **unmodified by us** |
| Project Icarus | `C:\Users\user\fly-cognition` | `7657c5e` | main | clean — **unmodified by us** |

---

## ALS compatibility

| # | requirement | status | evidence |
|---|---|---|---|
| A1 | `als_step(graph, state) -> (ALSFrame, state)` | **ADAPTED — PASS** | Real `GraphTemporalModel` behind a shim; `validate_als_substrate` → `valid: True`, `shape_probe_run: True`, `probed_on_copy: True` |
| A2 | ALS frame carries per-node features `[B,N,F]` | **PASS** | `aux['node_embeddings']` `[N,H]` → `[1,N,H]`; node identity preserved, no pooling |
| A3 | ALS accepts an external activity signal | **BLOCKED** | `grep icarus_activity` over the ALS → no matches; `metadata` never read by the encoder. **0** adapter codec params receive gradient. → `REQ-ALS-1` |
| A4 | ALS state carries across calls | **PASS** | `torch.float32` `[B, state_dim]`, differentiable; 21/21 params get non-zero grad through one adapter step |
| A5 | ALS input width is fixed at construction | **PASS (constraint)** | `GraphEncoder(in_dim=...)` — an activity port must not change existing models' width |
| A6 | ALS learning is untouched by the adapter | **PASS** | `OwnershipRegistry` + `UpdateArbiter` route global vs local updates; "local update cannot touch a global parameter" is a passing test |
| A7 | ALS graph schema differences handled by the adapter | **ADAPTED — PASS** | `num_graphs` absent in the prototype's `GraphData`; ALS node features are `[N,F]` not `[B,N,F]` → flatten + rebuild the disjoint-union batch vector |
| A8 | `TransformerTemporal` usable as an integration substrate | **NOT RECOMMENDED** | its `_cache` list lives outside the returned state — an external reset would silently keep the cache |

---

## Icarus compatibility

| # | requirement | status | evidence |
|---|---|---|---|
| I1 | `icarus_step(drive, state) -> (IcarusFrame, state)` | **FAIL** | no `icarus_step`, no `num_neurons`, no `dt`, no `parameters` on `FlySubstrate`. → `REQ-ICA-1/2/3` |
| I2 | substrate state carries across calls | **FAIL (BLOCKING)** | one call of 10 ms → **3 spikes**; two calls of 5 ms → **6 spikes**. `g`, refractory history and the kick ring buffer are internal to `simulate_lif`; only `init_v_mV` can be seeded |
| I3 | per-neuron drive accepted | **FAIL** | `StimulusPort` carries a population `rate_hz`; `_run` does `rate[p.slot] = p.rate_hz` → later ports overwrite. Max **3** independent channels. Measured: two ports in slot 1 at 10 Hz and 1000 Hz → the last won |
| I4 | per-timestep spike output | **FAIL** | `Observation.spike_counts` is a `dict[int,int]` of trial-level counts; `is_torch_tensor: false` |
| I5 | plasticity is genuinely applied (not computed and dropped) | **PASS** | `fly/api.py` L391: `self.matrix = self.learning.rule.apply(self.matrix).tocsr()` inside `run_trial` |
| I6 | plasticity confined to existing structural edges | **PASS** | `HebbianRule.apply` skips positions absent from the COO index; no edge creation |
| I7 | learning can be disarmed (probes never learn) | **PASS** | `LearningController` disarmed by default; `step()` never learns |
| I8 | deterministic under a seed | **PASS** | `np.random.default_rng(seed)` per call; `seed` is part of `InputEvent` and `Observation` |
| I9 | stable entry point with a versioned contract | **PASS** | `fly/api.py` API v1.0.0, `SCHEMA_VERSION = 1`; `from_snapshot()` loads run-007 in 0.02 s |
| I10 | lifecycle is explicit | **PASS (constraint)** | `Phase` state machine; **`reset()` returns the phase to `INITIALIZED`**, so a driver must `resume()` again afterwards |
| I11 | a documented, valid benchmark exists for propagation | **PASS with care** | `benchmarks/circuit_propagation` is **INVALIDATED** (1-hop closure → structural zero); cite `benchmarks_v2` only |
| I12 | autograd edge into the ALS | **NOT AVAILABLE** | ALS is torch, Icarus is numpy/scipy. The reverse channel is a one-way *information* channel, not a differentiable one |
| I13 | substrate scale is tractable | **PASS (constraint)** | closed subgraphs: run-004 2,939 neurons / 3,048 edges; run-005 4,293 / 6,789; run-006 47,889 / 1,278,154; run-007 40,290 / 336,245 |

---


---

## Stage 16 / E0 — status after the first real-substrate experiment

| id | requirement | status | evidence |
|---|---|---|---|
| A1 | `als_step` contract | **PASS — in production code** | `src/integration/als_real.py`; `tests/test_als_real.py` (9 tests), including a batching-equivalence test |
| A2 | per-node features, no pooling | **PASS** | the frame's features ARE the ALS's per-node embeddings (`torch.allclose`) |
| A4 | ALS state carries across calls | **PASS** | the caller threads it; a test catches a caller that forgets |
| A7 | schema differences handled by the adapter | **PASS** | `num_graphs`, node-feature rank, and the **edge-index offset** for disjoint-union batching — the last was a real bug, caught by the batching-equivalence test |
| A3 | ALS consumes an external activity signal | **BYPASSED — interim** | the real ALS cannot read `metadata`; E0 delivers the response through a **reserved node-feature column** instead, which the ALS consumes through its ordinary `input_proj`. `REQ-ALS-1` still outstanding; the upgrade is a delivery-route change, not a code change |
| I1 | `icarus_step` contract | **PASS — in production code** | `src/integration/icarus_real.py`; `tests/test_icarus_real.py` (9 tests) |
| I2 | substrate state carries across calls | **FAIL — unchanged** | still a whole-trial simulator; Option A drives one trial per ALS step instead of asking for bin-level stepping |
| I3 | per-neuron drive accepted | **BYPASSED in the integration; IMPLEMENTED + PROVEN at module level** | In the integration, `PopulationRateQuantiser` reduces the per-neuron drive to the three population rates and records the requested drive, the delivered rate and the within-population spread discarded. **Separately**, `requirements/reference/lif_stateful.py` implements a true per-neuron membrane-drive hook (`step_lif(..., drive=...)`), demonstrated in `req_ica_1_proof.json`. It is **not adopted by the Icarus repository** and **not yet exercised in the integration path**. |
| I4 | per-timestep spike output | **FAIL in the integration; IMPLEMENTED + PROVEN at module level** | The integration's frame carries trial spike COUNTS, and says so. **Separately**, `lif_stateful.step_lif` returns per-timestep spikes (demonstrated: 200 timesteps of 0.1 ms, 5 spikes, each visible). **Not adopted by the Icarus repository** and **not yet exercised in the integration path.** |
| I5 | plasticity genuinely applied | **PASS** | unchanged; `step()` still never learns, and a test asserts the weight hash is unchanged |

| A3 | ALS consumes an external activity signal | **PROVEN + REFERENCE PATCH — not adopted** | `requirements/reference/ALS_activity_port.patch`: the ALS's own suite 126 passed before and after; the port changes the representation by 1.1663; gradients reach the projection; the port is optional. **Not applied to the ALS repository** — the ALS agent owns that decision. The E0 interim route (a reserved node-feature column) remains in use until it is. |
| I1 | `icarus_step` contract | **PASS — in production code** | `src/integration/icarus_real.py`; `tests/test_icarus_real.py` (9 tests) |
| I2 | substrate state carries across calls | **PROVEN + REFERENCE MODULE — not adopted** | `requirements/reference/lif_stateful.py`: spike times identical to `simulate_lif`, final membrane bitwise identical (max abs diff 0.000e+00), and bin-wise driving reproduces the single trial (3 = 3 spikes, where the whole-trial-only API gives 3 vs 6). **Not applied to the Icarus repository.** |

### E0 result (real ALS + real Icarus, held-out, 5 seeds × 2 restarts)

| comparison | difference | verdict |
|---|---|---|
| hybrid − ALS alone | **+0.3538 ± 0.0919** (5W/0L/0T) | **SIGNIFICANT** |
| hybrid − shuffled response | **+0.3615 ± 0.1150** (5W/0L/0T) | **SIGNIFICANT** |
| hybrid − random channel | **+0.3385 ± 0.0785** (5W/0L/0T) | **SIGNIFICANT** |
| ALS alone − shuffled response | +0.0077 ± 0.0708 | not significant |

Baseline: the **majority-class rate of the exact test split, 0.6923 — not
0.5**. Identifiability gate passed: the label is below the majority rate
from the ALS's own features (linear 0.6111, nonlinear 0.6667) and 1.0000
from the Icarus's readout, with the substrate's own 41.5 Hz threshold
reproducing the label at 100% agreement.

Verified by `prototypes/verify_e0.py` — 41 checks, 0 failures.

## Requirements register

| id | to | summary | status | blocks |
|---|---|---|---|---|
| REQ-ALS-1 | ALS agent | a documented external activity input port | **REQUESTED** | the reverse channel; Experiments E1, E3 |
| REQ-ICA-1 | Icarus agent | a stateful stepping API (state in → state out) | **REQUESTED** | the memory-horizon mechanism; Experiment E2 |
| REQ-ICA-2 | Icarus agent | a per-neuron drive channel | **REQUESTED** | differentiated drive |
| REQ-ICA-3 | Icarus agent | a per-timestep spike output | **REQUESTED** | fine-grained inter-system timing |

Documents: `requirements/REQUIREMENTS_FOR_ALS_AGENT.md`,
`requirements/REQUIREMENTS_FOR_ICARUS_AGENT.md`.

---

## Changelog

### 2026-11-06 — reconnaissance against the real repositories

- Repository inventory, capability assessments, compatibility matrix,
  representation analysis, dependency map, proposed architecture, experimental
  programme, roadmap and risk register: `RECONNAISSANCE_REPORT.md`.
- New: `prototypes/real_substrate_readiness_probe.py` —
  imports both real repositories read-only, wraps them in shims, runs the
  prototype's own validators, and measures the blockers. Results:
  `prototypes/results/real_substrate_readiness.json`.
- New: `requirements/` — the two requirement documents.
- **Corrected in place**: `ALS_ICARUS_ADAPTER.md` and
  `HYBRID_ARCHITECTURE_REPORT.md` previously stated that the real-substrate
  contract tests were "not executable — the real repository is outside the
  project directory and is not in scope". That is no longer true; both were
  run, and the results are recorded above. The correction is stated in the
  documents rather than made silently.
- **Neither external repository was modified.** Both verified clean
  (`git status --short` → 0 lines) after the audit.
