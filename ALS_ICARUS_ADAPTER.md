# ALS ↔ Icarus Adapter — Integration Contract

**Status:** built and verified. `src/integration/` — 30 contract tests, a
12-check end-to-end demo, all passing.

**Constraint honoured:** neither Project Icarus nor the Artificial Learning
System is modified. The adapter reaches them only through structural
Protocols, so both repositories are left untouched and their cores are
unchanged.

---

## 0. Why this is a separate module

The adapter is *not* a modification of either architecture, and it is *not*
another integration *strategy*. `src/strategies/` contains strategies that
**merge** the two paradigms into one parameter space (`SiLIFIntegration`
fuses the spiking neuron and the SSM into a single module).

This module does the opposite: it keeps the two architectures **separate**
and puts a translation layer between them. That is what the reviewer asked
for, and it is also what the Stage 15 evidence supports — a unified
parameter space with a single mean-pooled readout is *structurally dead* on
node-identity tasks.

```
src/
  integration/
    protocols.py            # what the adapter needs from each side
    state.py                # shared state, consolidation, learning ownership
    als_icarus_adapter.py   # the adapter
    reference_substrates.py # test doubles (NOT the real ALS/Icarus)
```

---

## 1. What each side must provide

Both sides are described by `typing.Protocol` (structural typing), so
**no inheritance and no imports from the external repositories** are
needed. Any object with these members works.

### ALS side (`ALSSubstrate`)

| member | meaning |
|---|---|
| `dt: float` | ALS's native step, in seconds |
| `als_step(graph, state) -> (ALSFrame, new_state)` | consume a graph, return one frame and the new ALS-owned state |
| `parameters()` / `named_parameters()` | so the adapter can register parameter ownership |

The substrate returns its state and receives the same one back. It stays
the sole owner of its memory.

### Icarus side (`IcarusSubstrate`)

| member | meaning |
|---|---|
| `dt: float` | Icarus's native bin, in seconds |
| `num_neurons: int` | how many neurons the substrate has |
| `icarus_step(drive, state) -> (IcarusFrame, new_state)` | consume a per-neuron drive current `[B, N_neurons]` |
| `parameters()` / `named_parameters()` | as above |

---

## 2. The five questions, answered

### 2.1 How does ALS send information to Icarus?

`ALSFrame.node_features` `[B, N, F]` → `DriveEncoder` → **per-neuron drive
current** `[B, M]`.

The drive is **never pooled**. Stage 15 measured that a mean-pooled
representation is invariant to a rotation that flips the label on 100 % of
samples — so pooling at the boundary would destroy the node identity the
whole integration exists to carry.

When `N ≠ M`, an explicit **correspondence matrix** `[N, M]` maps ALS nodes
to Icarus neurons. It starts as a one-to-one bijection (so nothing leaks)
and is a `nn.Parameter`, so it can be learned or replaced with an
anatomical map.

*Measured:* a signal at ALS node 3 changes **only** Icarus neuron 3's
drive (`max change elsewhere: 0.000e+00`).

### 2.2 How does Icarus return neural activity and state?

`IcarusFrame` carries:

- `spikes` `[B, M]` — binary
- `membrane` `[B, M]` — continuous
- `spiking_state` — **Icarus's own state, opaque to the adapter**

The adapter never inspects or mutates the spiking state.

### 2.3 How is information represented across both?

Two distinct representations, bridged by two explicit codecs:

| side | representation |
|---|---|
| ALS | continuous dense vectors, node-level and graph-level |
| Icarus | binary spikes + continuous membrane potential |

The bridge is a learned projection in each direction. Neither side's
representation is forced into the other's.

### 2.4 How does each subsystem handle timing?

`TimingContract` exposes **two inverse ratios**, because the relationship
can go either way and the adapter must not assume one:

| quantity | meaning |
|---|---|
| `als_steps_per_bin` | how many ALS steps fit in one Icarus bin (may be < 1) |
| `icarus_bins_per_als_step` | how many Icarus bins fit in one ALS step (may be < 1) |

A general time accumulator in the adapter handles both regimes:

- **ALS faster** (`als.dt < icarus.dt`): several ALS steps accumulate inside
  one Icarus bin; their drives are **reduced** (`mean` / `last` / `sum`)
  to one drive, and Icarus advances once.
- **ALS slower** (`als.dt > icarus.dt`): one ALS step spans several Icarus
  bins; the single drive is held, and Icarus advances several times.

Neither case silently changes either substrate's clock. The shared-state
bus counts **bins**, so a step spanning ten bins advances it by ten.

*Measured:* ALS at 10 ms, Icarus at 1 ms → 10 Icarus bins per ALS step;
ALS at 1 ms, Icarus at 10 ms → 10 ALS steps per Icarus bin, one Icarus
advance.

### 2.5 How are learning updates coordinated?

Two layers, both structural rather than procedural:

**`OwnershipRegistry` (construction time).** Every parameter has exactly
one owner — `ALS_GLOBAL` (BPTT), `ICARUS_LOCAL` (local plasticity), or
`FROZEN`. Registering the same parameter under two owners **raises**
`LearningConflictError`. A conflict cannot be *set up*, not merely
detected.

**`UpdateArbiter` (step time).** Local plasticity updates are queued
separately from the global step and applied in a fixed order — **global
first, then local** — and only to parameters they own. A local update
aimed at an ALS-owned parameter raises rather than silently clobbering the
global update.

The global (BPTT) update itself is applied by the training loop's
optimiser; the arbiter records the ordering and applies the local delta,
so the two paths cannot interleave on the same tensor.

*Measured:* a local update changes the Icarus parameter by exactly the
submitted delta; a local update aimed at an ALS parameter is **blocked**;
the ALS parameter is untouched.

---

## 3. Shared state and memory coordination

### Should Icarus provide neural activity patterns to ALS?

**Yes, by default** (`als_activity_channel=True`), and independently
switchable. Icarus activity is encoded into **per-node** ALS features
`[B, N, F_act]`.

Critically, it is delivered as a **separate input port**
(`graph.metadata['icarus_activity']`), **not** concatenated onto
`node_features`. Concatenation would have forced ALS's input encoder to
grow by `F_act` dimensions — i.e. it would have required modifying ALS.
With the separate port, **ALS's input width never changes** and ALS
chooses whether to use the activity at all.

*Measured:* a spike at Icarus neuron 5 changes **only** ALS node 5's
activity.

### Should ALS provide contextual information to Icarus?

**Yes, by default** (`icarus_context_channel=True`), and independently
switchable. ALS's graph-level context drives the per-neuron drive current.

### Should both maintain independent memories?

**Yes — and this is enforced, not merely intended.**

- The adapter owns **no substrate memory**. It carries `ALSFrame.continuous_state`
  and `IcarusFrame.spiking_state` opaquely.
- `SharedStateBus` is **one-way**: substrates *read* from it, and nothing
  is ever written back into a substrate's own state.
- ALS's own state evolution is **bit-identical** with and without the
  adapter — measured max difference `0.000e+00`.

### How do we prevent conflicting updates?

Ownership registry (construction) + update arbiter (step). See §2.5.

### How do we distinguish temporary activation from persistent knowledge?

`SharedSignal.lifetime` is explicit, and the two are never conflated:

| lifetime | meaning | lifetime in the bus |
|---|---|---|
| `transient` | **activation** — live now, gone at the end of the bin | dropped at `end_bin` |
| `persistent` | **knowledge** — survived consolidation | survives until cleared |

`ConsolidationPolicy` decides when an activation becomes knowledge. It
requires **consecutive agreement** (cosine similarity ≥ `min_agreement`
for `min_consecutive` consecutive bins) and optionally a **supervision
signal**. It fires **once per consensus episode** — a continuing consensus
does not re-consolidate on every bin, which would flood the ledger — but a
broken and re-established consensus can consolidate again, because the
knowledge genuinely changed.

Only consolidated signals are recorded in the `MemoryLedger`. The ledger
therefore contains **knowledge only**, never activation.

*Measured:* after 12 steps the transient view is **empty**, the persistent
view holds `als_context` and `icarus_activity`, and the ledger contains
exactly one entry per signal.

---

## 4. Using it

```python
from src.integration import AdapterConfig, ALSICarusAdapter

adapter = ALSICarusAdapter(
    als, icarus,
    AdapterConfig(als_feature_dim=64, icarus_feature_dim=32,
                  num_nodes=n_nodes, min_consecutive=3),
    num_nodes=n_nodes,
)
adapter.register_substrate_parameters()   # one owner per parameter
adapter.reset(batch_size)

for t in range(n_steps):
    out = adapter.step(graph, targets=targets)
    # out.drive              [B, M]  per-neuron drive
    # out.activity_per_node  [B, N, F_act]
    # out.shared             {name: SharedSignal}
    # out.consolidated       names promoted to knowledge this step

# route a local plasticity update
adapter.submit_local_update('icarus.input_gain', icarus.input_gain, delta)
adapter.apply_updates()      # global ordering recorded, local delta applied
```

### Swapping in the real ALS / Icarus

Nothing in `src/integration` changes. The real substrates only need the
members in §1. `reference_substrates.py` contains `ToyALS` / `ToyIcarus`
which are **test doubles, not reimplementations** — they exist so the
adapter is executable and testable without touching either repository.

---

## 5. Verification

| artefact | what it checks |
|---|---|
| `tests/test_als_icarus_adapter.py` | 30 contract tests: per-neuron drive, per-node activity, no leakage, both clock regimes, ownership conflicts, consolidation semantics, separate memories |
| `prototypes/demo_als_icarus_adapter.py` | 12 end-to-end measurements with printed numbers |
| `prototypes/results/adapter_demo.json` | the stored measurements |

Run:

```
python -m pytest tests/test_als_icarus_adapter.py -v
python prototypes/demo_als_icarus_adapter.py
```

---

## 6. What is deliberately NOT in this module

- **No merging of the two architectures into one parameter space.** Stage 15
  showed that a unified space with a mean-pooled readout is structurally
  blind to node-identity tasks.
- **No modification of either external repository.**
- **No anatomical mapping.** The correspondence matrix is a learnable
  parameter initialised as a bijection; wiring the real human-connectome
  or Drosophila anatomy into it is the next piece of work, not this one.
- **No decision about what ALS should *do* with the activity.** The adapter
  delivers it on a separate port; ALS's use of it is ALS's business.
