# REQUIREMENTS FOR THE PROJECT ICARUS DEVELOPMENT AGENT

**From:** Hybrid Integration Prototype
**Repository:** `C:\Users\user\fly-cognition`
**Date:** 2026-11-06
**Status:** REQUEST — nothing has been changed in the Icarus repository.

Three requirements, ordered by how much they block. All three are
**additive**: the frozen `simulate_lif` semantics, the existing harnesses and
the historical results must remain untouched.

---

## REQ-ICA-1 — a stateful stepping API (BLOCKING)

### The need

The integration's measured mechanism is a **long memory horizon**: the
benefit comes from the spiking substrate's accumulated state, and shortening
that horizon removes it (prototype control: +0.2902 ± 0.1948, 5 wins / 0
losses / 1 tie, CI excludes zero).

For that horizon to be useful to a subsystem running on a different clock,
the substrate must be drivable **one bin at a time with its state carried
across calls**.

### The measured problem

`fly/dynamics/lif.py::simulate_lif` is a whole-trial function. Its internal
state — the synaptic conductance `g`, the refractory history `last_spike`, and
the pending-kick delay ring buffer — lives and dies inside one call. The
only state that can be seeded across calls is `init_v_mV`, the membrane
potential. Seeding `v` but not `g` is not a partial state carry; it is a
different system.

**Measured**, on the real run-007 substrate:

```
one call of 10 ms                 -> 3 spikes
the same trial as two 5 ms calls  -> 6 spikes
```

Driving the substrate in bins does not reproduce the continuous trajectory.

### What is being asked

An **additive** stateful stepping API beside the existing function, e.g.:

```python
@dataclass(frozen=True)
class LIFState:
    v: np.ndarray          # membrane potential
    g: np.ndarray          # synaptic conductance
    last_spike: np.ndarray # refractory history
    ring: np.ndarray       # pending-kick delay buffer
    ring_targets: list     # pending-kick targets

def step_lif(connectivity, node_ids, params, state, drive=..., dt_ms=...) -> (spikes, state)
```

with `simulate_lif` re-expressed as a loop over `step_lif` — so the two agree
**bit-for-bit** on the existing benchmarks. That equality should be a test,
not a claim: it is the same discipline the existing `probe_brian2_refractory.py`
work established.

### Constraints

- **The frozen semantics must not move.** The event order (refractory mask →
  exact coupled update → threshold check → kick delivery → Poisson kicks →
  reset + delayed-kick scheduling) is the reference-validated core.
- The existing harnesses must keep importing `simulate_lif` and produce
  bit-identical results.
- `run_trial`'s plasticity observation path must be unaffected.

---

## REQ-ICA-2 — a per-neuron drive channel

### The measured problem

The adapter's `DriveEncoder` produces a current tensor `[B, M]` — one value
per neuron. The Icarus input schema is `StimulusPort(name, body_ids, rate_hz,
slot∈{1,2,3}, role)`, and `fly/api.py::_run` does:

```python
by_slot[p.slot].extend(p.body_ids)
rate[p.slot] = p.rate_hz
```

Every body id in a slot shares **one** rate, and a later port in the same
slot **overwrites** an earlier one. **Measured:** two ports in slot 1 with
rates 10 Hz and 1000 Hz → 7 spikes, 2 counted neurons; the last rate won.

So the real substrate accepts at most **three independent population rates**.

### What is being asked

An optional way to deliver a **per-neuron continuous drive** — the analogue of
the `stimulated` Poisson populations, but with a value per neuron rather than
a shared rate. A natural form is an additional `InputEvent` field carrying a
`[n_neurons]` drive vector (or a sparse subset), applied on the same schedule
as the existing kicks.

### Constraints

- Existing `InputEvent`s must remain valid; a new field must default to
  absent.
- `schema_version` is currently 1 and the API rejects mismatched versions
  with `SchemaError`. Either the new field is added under version 1 as
  optional-and-defaulted, or the schema version is bumped with a documented
  migration — the Hybrid Prototype's side can follow either, but the choice
  must be stated.

---

## REQ-ICA-3 — a per-timestep spike output

### The measured problem

`Observation.spike_counts` is a `dict[int, int]` — **trial-level counts**,
not a per-timestep tensor. The adapter's `ActivityEncoder` expects a
`[B, M]` spike tensor per step.

Trial-level counts are workable for a coarse integration, but they cannot
express *when* a neuron fired, which is what a spiking population's temporal
structure actually carries.

### What is being asked

An optional per-timestep output alongside the existing counts — e.g. a
`spike_matrix` of shape `[n_steps, n_neurons]` (sparse), or a
`spike_times` mapping already present on `LIFRun.spike_times` exposed through
the `Observation` contract.

### Constraints

- `Observation.to_dict()` must stay JSON-serialisable; a sparse representation
  or a compact encoding will be needed.
- The existing `Observation` fields must keep their meaning.

---

## What the Hybrid Integration Prototype will do

- Provide the adapter-side implementation for each requirement as it lands.
- Supply contract tests that fail before the requirement and pass after.
- Not modify the Icarus repository.
- Quantise the ALS→Icarus drive to three population rates as an **interim**
  workaround if REQ-ICA-2 is not forthcoming — and **measure the cost of that
  quantisation** rather than assuming it is acceptable.

## A PROVEN REFERENCE IMPLEMENTATION IS INCLUDED (2026-11-06)

`requirements/reference/lif_stateful.py` — proposed as an **ADDITIVE**
module at `fly/dynamics/lif_stateful.py`. `fly/dynamics/lif.py` is not
modified, and `simulate_lif` remains the function every frozen harness
imports.

Every claim below is **PROVED** against the real repository
(`prototypes/verify_req_ica_1.py` → `prototypes/results/req_ica_1_proof.json`):

| claim | result |
|---|---|
| **Equivalence** — `simulate_lif_stateful` reproduces `simulate_lif` | **spike times identical**, final membrane **bitwise identical** (max abs diff **0.000e+00**), 5 spikes both ways |
| **The point of REQ-ICA-1** — bin-wise driving reproduces the single trial | one 10 ms call → **3 spikes**; two 5 ms bins → **3 spikes**. **Identical.** |
| **REQ-ICA-2 hook** — a per-neuron membrane drive | accepted; with `drive=None` the dynamics stay bit-identical to the original |
| **REQ-ICA-3 hook** — per-timestep spikes | 200 timesteps of 0.1 ms, 5 spikes, each visible per step |

**The contrast with today's behaviour is the requirement's whole point:**

| | one 10 ms call | two 5 ms calls |
|---|---|---|
| current `simulate_lif` | 3 spikes | **6 spikes — a different trajectory** |
| with `lif_stateful.py` | 3 spikes | **3 spikes — identical** |

The state the module carries is exactly the state the original keeps
internal to one call: `v` (membrane), `g` (synaptic conductance),
`last_spike` (refractory history), the delayed-kick **ring buffer** and
its target lists, the step index, and the **RNG state** — because the
substrate's stochasticity is part of its state, and a bin boundary that
reset it would make the trajectory depend on the bin size.

`step_lif` is a single-timestep transcription of the original's inner loop
including the order of every operation and the order in which the Poisson
streams are drawn (slot 1, then 2, then 3). The bit-for-bit equivalence is
what makes the decomposition safe to adopt.

**This module is a proposal, not an application.** It has not been applied
to the Icarus repository, and the Icarus development agent owns that
decision.

## Verification that closes the requirements

- **REQ-ICA-1:** one call of 10 ms and two calls of 5 ms produce identical
  spike counts on the real substrate; and `step_lif` agrees with
  `simulate_lif` bit-for-bit on the existing benchmarks.
- **REQ-ICA-2:** two neurons in one slot can be driven at different rates.
- **REQ-ICA-3:** the per-timestep output's spike total equals
  `Observation.n_spikes`.

---

## One observation, offered as a note rather than a requirement

`benchmarks/circuit_propagation/INVALIDATED.md` records that the v1
propagation result was a **structural zero** caused by a 1-hop-closed
subgraph. That is good practice and the diagnosis is preserved in the
repository. The Hybrid Integration Prototype will cite only
`benchmarks_v2` for any propagation claim. No action is requested.
