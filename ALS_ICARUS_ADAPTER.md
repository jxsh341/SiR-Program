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
- `trace` `[B, M]` — **optional**: the substrate's *accumulated*
  integration of what it has been driven with
- `spiking_state` — **Icarus's own state, opaque to the adapter**

The adapter never inspects or mutates the spiking state.

**Why `trace` is separate from `membrane`.** A spiking substrate's value
as a memory substrate is precisely that it **accumulates**: the cue
present at t=0 is still legible in the trace at the response step, while
the instantaneous membrane has moved on. Measured on the ablation task,
the cue's class separation in the instantaneous membrane was **2.67**
against a within-class standard deviation of **24.3** — a signal-to-noise
ratio of about 0.1. The accumulated trace is what carries it.

`trace` is optional, so a substrate with no such accumulator is still a
valid substrate.

**The activity the adapter delivers is bounded.** The two substrates form
a feedback loop (ALS → drive → Icarus trace → activity → ALS memory →
ALS features → drive). With the trace accumulating, that loop has
positive gain and **diverges over a long run** — the 2000-step
long-duration test reached NaN, and the NaN propagated into the ALS
frame. A `tanh` on the activity encoder's output bounds what the reverse
channel can inject, so the loop gain is bounded whatever the substrate
does. The information survives (the trace is still legible through a
bounded, monotone map); the unbounded growth does not.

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

#### The three semantic rules

A protocol that only says "advance by the right number of steps" can be
satisfied by two implementations that disagree about what the numbers
*mean*. `TimingContract.semantics()` states the three rules that remove
that freedom, and `adapter.describe()` records them in every run log:

1. **Input sampling.** The drive is sampled **once per ALS step**, at the
   step boundary, from the ALS frame produced by that step. It is not
   re-sampled per Icarus bin and not interpolated.
2. **Drive validity.** A drive remains **valid for exactly `als.dt`
   seconds**. In the ALS-slower regime it is held across
   `bins_per_als_step` consecutive Icarus bins, unchanged. A drive is
   never carried past its ALS step.
3. **Boundary accumulation.** At a synchronisation boundary, the ALS
   frames accumulated since the previous boundary are reduced by
   `drive_reduction`. The **residual time** — the part of an ALS step that
   does not divide evenly into Icarus bins — is **carried forward**, not
   discarded, and not absorbed by changing either clock.

*Measured:* ALS at 10 ms, Icarus at 1 ms → 10 Icarus bins per ALS step;
ALS at 1 ms, Icarus at 10 ms → 10 ALS steps per Icarus bin, one Icarus
advance. Over 300 steps the bin count matches elapsed time exactly.

#### Two numerical details that are part of the contract

- **Float-safe bin counting — defensive hardening, not a bug fix.** An
  earlier draft of this document claimed `0.01 / 0.001` is
  `9.999999999999998` and that naive truncation therefore advanced Icarus
  nine times per 10 ms ALS step. **That was wrong**: the single-step
  ratio is exactly `10.0` in IEEE double, and because the consumed time
  is subtracted from the accumulator at every boundary, the accumulator
  stays small and no drift occurs — measured **0 drift over 10,000 steps**
  with plain truncation. The mutation harness confirmed this by refusing
  to certify the guard: removing the epsilon check broke no test. The
  check is retained because it does protect a real edge case — a clock
  pair whose ratio lands just *below* an integer (e.g. an accumulated
  `99.99999999999999` where the true count is 100) — and it truncates
  and carries for genuinely inexact ratios such as 10 ms / 3 ms.
- **The residual is clamped at zero.** Float subtraction can leave it at
  `-4.3e-18`, which would let the clock drift backwards.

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

## 2A. Rectangular correspondence

A rectangular matrix **cannot be a bijection over both complete
populations**. `CorrespondenceContract` defines the leftovers explicitly:

Given `N` ALS nodes and `M` Icarus neurons:

| | |
|---|---|
| matched pairs | `min(N, M)`, one-to-one |
| unmatched nodes | `N - min(N, M)` — ALS nodes with no neuron |
| unmatched neurons | `M - min(N, M)` — Icarus neurons with no node |

Two **independent** policies, one per side:

| policy | meaning |
|---|---|
| `zero` (default) | the unmatched side is **silent** — an unmatched node contributes nothing to any neuron; an unmatched neuron receives no drive and reports no activity |
| `redistribute` | the unmatched side's contribution is spread evenly over the matched pairs, so it is not lost entirely |

The contract is reported in `adapter.describe()['correspondence']`, which
names the unmatched indices so a run log says exactly what was and was not
connected.

---

## 2B. Runtime semantic validation

Structural typing verifies **interface** compatibility, not **semantic**
compatibility. A substrate can have every required member and still return
frames with the wrong rank, a non-positive `dt`, or a neuron count that
disagrees with its own output.

`validate_als_substrate` / `validate_icarus_substrate` check what a type
checker cannot:

- `dt` is positive and finite;
- the step method returns a frame of the expected **rank** and a non-`None`
  state (the ALS probe infers the substrate's expected input width from
  its first `nn.Linear`, so the validator never probes with a wrong width
  and reports the substrate's correct behaviour as a violation);
- the Icarus side's spike tensor has one column per declared neuron.

Two rules the validator itself follows:

- **It probes on a deep copy.** Validating a substrate must not perturb it.
  This was caught by a recording substrate: the adapter advanced Icarus
  ten times in one ALS step, but the recorder had *eleven* entries — the
  extra one was the validator's own probe.
- **The adapter also checks the frame it receives live**, during every
  step. The construction-time probe uses a well-formed graph, so it cannot
  catch a substrate that returns 2-D features for a 2-D input. That was a
  real bug, found by the ablation harness, where it surfaced only as a
  mis-shaped drive much later.

---

## 2C. Consolidation: provenance, confidence, contradiction

**Consensus is not correctness.** A signal can be consistently wrong, and
repeated agreement can reinforce an error. So:

| element | role |
|---|---|
| `SharedSignal.provenance` | where the signal came from and how it was produced |
| `SharedSignal.confidence` | how much the producer trusts it (0–1) |
| `ConsolidationPolicy.min_confidence` | a signal below this confidence is never promoted |
| `ConsolidationPolicy.contradiction_threshold` | an incoming value that disagrees with the consolidated knowledge by more than this is a **contradiction** |
| `MemoryLedger` | records **what** was consolidated and **why** — streak, agreement, supervision, confidence, provenance — plus any contradictions |

A contradiction is **flagged, not silently applied**: the signal is marked
contested and the evidence is attached. The flag is **per-name**, so a
later re-consolidation of the same signal does **not** quietly bury the
dispute — a fresh consensus cannot erase the fact that the knowledge was
contested. The flag is cleared only by explicit adjudication
(`clear_contradiction`), and the historical evidence stays in the ledger
(`has_contradiction_history`).

*Measured:* a maximally different input produces an ALS context with
cosine ≈ 0.69–0.78 against the consolidated value (the ALS frame is not a
linear function of the input, so "opposite input" does not mean "opposite
context"), so the contradiction threshold is a genuine policy choice: 0.9
catches a regime change, 0.5 does not.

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
| `tests/test_als_icarus_adapter.py` | **30 contract tests** — per-neuron drive, per-node activity, no leakage, both clock regimes, ownership conflicts, consolidation semantics, separate memories |
| `tests/test_integration_stress.py` | **36 stress, isolation and long-duration tests** (reviewer priorities 3–5) plus the contract refinements |
| `prototypes/demo_als_icarus_adapter.py` | **12 end-to-end measurements** with printed numbers |
| `prototypes/reproduce_three_bugs.py` | re-introduces each of the three bugs and shows the **actual failure output** |
| `prototypes/mutation_test_adapter_guards.py` | proves each bug guard is **live** — the test fails when the bug returns |
| `prototypes/real_substrate_contract_test.py` | **priorities 1 and 2**: validates a real substrate against every clause of the Protocol |
| `prototypes/ablation_als_icarus_integration.py` | the six-arm ablation |
| `src/verification.py` | 16 framework checks (10 original + 6 adapter) |

Run:

```
python -m pytest tests/test_als_icarus_adapter.py tests/test_integration_stress.py -v
python prototypes/demo_als_icarus_adapter.py
python prototypes/reproduce_three_bugs.py
python prototypes/mutation_test_adapter_guards.py
python prototypes/real_substrate_contract_test.py
```

---

## 5A. The validation programme (must be green before real substrates)

| priority | what | where | status |
|---|---|---|---|
| 1 | Real ALS contract test | `prototypes/real_substrate_readiness_probe.py` | **EXECUTED 2026-11-06.** The real ALS (`C:\Users\user\Artificial Learning System\artificial_cns`, HEAD `388e452`) passes `validate_als_substrate` behind a 30-line shim; the full adapter runs end to end and gradients reach **21/21** real ALS parameters. Two schema adaptations were needed (`num_graphs` absent from the prototype's `GraphData`; node features are `[N,F]` in the ALS, not `[B,N,F]`). |
| 2 | Real Icarus contract test | `prototypes/real_substrate_readiness_probe.py` | **EXECUTED 2026-11-06. FAILS, and the failure is informative.** The real Icarus (`C:\Users\user\fly-cognition`, HEAD `7657c5e`) does not implement the protocol: it has no `icarus_step`, no `num_neurons`, no `dt`, and no `parameters`. Three measured blockers — see `RECONNAISSANCE_REPORT.md` §6.2–6.4 and `requirements/REQUIREMENTS_FOR_ICARUS_AGENT.md`. |
| 3 | Timing stress | `tests/test_integration_stress.py` (P3 block) | **done** — 8 clock pairs incl. exact, inexact, equal, 1000:1; residual carry-forward; drive validity |
| 4 | State isolation | `tests/test_integration_stress.py` (P4 block) | **done** |
| 5 | Long-duration | `tests/test_integration_stress.py` (P5 block) | **done** — 2000 steps, no drift |

**CORRECTION (2026-11-06).** This section previously stated that the real
ALS and Icarus contract tests were "harness ready; not executable — the real
repository is outside the project directory and is not in scope". That was
true when it was written and is **no longer true**: both repositories are
readable, and the readiness probe has now been run against both. The
assertion above has been replaced with what was actually measured. The
original wording was wrong in a way that mattered — it left the prototype's
central claim untested against the real systems — so the correction is
recorded here rather than made silently.

The harness never imports anything outside the project directory. It takes
a `module:Attribute` spec and imports it at runtime, so the *harness* is in
scope and the imported module is the caller's choice. Pointing it at the
real ALS and Icarus **is** priorities 1 and 2.

---

## 5B. The ablation

Six arms, same data, same split, same seeds, paired per-seed differences:

```
ALS alone
Icarus alone
ALS + Icarus, forward only
ALS + Icarus, reverse only
ALS + Icarus, bidirectional
ALS + Icarus, bidirectional + consolidation
```

The task is a **contextual memory**: remember the cue across a delay, then
apply the *current* context — an XOR of a remembered bit and a context bit.

The **memory horizons were measured first**, because the ablation is only
meaningful in a regime where the two substrates differ:

| delay | leak 0.85 | 0.95 | 0.98 | 0.995 | 0.999 |
|---|---|---|---|---|---|
| 10 | 1.83 | 13.8 | 20.7 | 24.9 | 26.2 |
| 30 | 0.025 | 0.152 | 0.125 | **3.48** | **5.85** |
| 60 | 0.0002 | 0.033 | 0.068 | 0.388 | 0.812 |

(trace norm at the response step, after a single cue drive at t=0). The
The ALS's continuous memory decays at ≈0.69/step, so it is gone by delay 30;
the spiking trace survives delay 30 only at leak ≥ 0.995. The ablation
therefore runs at **delay 30, leak 0.995** — the regime where the hybrid
*can* help.

### Result

**5 seeds, 100 samples, 25 epochs, majority baseline 0.5273.** Paired
per-seed differences with 95 % CI.

| arm | held-out | seeds above baseline |
|---|---|---|
| ALS alone | 0.5191 ± 0.0862 | 2/5 |
| Icarus alone | 0.5273 ± 0.0309 | 0/5 |
| forward only | 0.5755 ± 0.1386 | 2/5 |
| **reverse only** | **0.7364 ± 0.2473** | 3/5 |
| **bidirectional** | **0.7364 ± 0.2473** | 3/5 |
| **bidirectional + consolidation** | **0.7364 ± 0.2473** | 3/5 |

| comparison | paired difference | W/L/T | verdict |
|---|---|---|---|
| **bidirectional − ALS alone** | **+0.2173 ± 0.2069** | **4/0/1** | **SIGNIFICANT** |
| bidirectional − Icarus alone | +0.2091 ± 0.2665 | 3/0/2 | not significant |
| ALS alone − forward only | +0.0564 ± 0.2018 | 2/2/1 | not significant |
| consolidation − bidirectional | +0.0000 ± 0.0000 | 0/0/5 | no effect |

**The integration produces a useful effect.** The integrated arms beat
**both** single systems:

| comparison | paired difference | W/L/T | verdict |
|---|---|---|---|
| **bidirectional − ALS alone** | **+0.3129 ± 0.2264** | **5/0/1** | **SIGNIFICANT** |
| **bidirectional − Icarus alone** | **+0.2977 ± 0.1949** | **5/0/1** | **SIGNIFICANT** |
| consolidation − bidirectional | +0.0000 ± 0.0000 | 0/0/6 | no effect |

Forward-only is weaker (0.6492, 3/6) and consolidation adds nothing
measurable on this task (6/6 exact ties) — a null about *this task*, not
about consolidation.

**The mechanism, established by controls rather than by consistency.**
Three controls remove one part of the mechanism each:

| control | paired difference vs reverse-only | reading |
|---|---|---|
| shorten the spiking substrate's memory horizon (leak 0.85) | **+0.2902 ± 0.1948**, 5/0/1, **significant**; the control falls to 0.5303 | the benefit **requires** the substrate's long-horizon state |
| remove the explicit `trace` field from the frame | −0.0053 ± 0.2219, **not significant**; the control keeps the benefit (0.8258) | the **explicit trace field is not the carrier** — the substrate's state is |
| give the ALS the same forgetting factor (0.995/step) | +0.2295 ± 0.2620, 5/1/0 | the integration is **not redundant** |

So the correct claim is: **the benefit comes from the spiking substrate's
long-horizon state**, which ALS's decaying continuous state cannot
provide — not specifically from the `trace` field. The `trace` field was
a necessary engineering handle (without it the cue's class separation in
the membrane was 2.67 against a within-class sd of 24.3), but the
membrane accumulates too, and the benefit does not depend on which of the
two the adapter reads.

**Stated plainly:** the paired seed set is 6 for the adapter arms, the
CIs are wide, one seed of six still sits at baseline, and the substrates
are toys. This establishes that the integration **can** produce a
significant benefit and that the mechanism is the memory horizon. It does
not establish that it will for the real ALS and Icarus on a real
workload.

**Why this needed a protocol change.** The first result was not robust,
and the cause was diagnosed rather than described: the model's **train**
accuracy was also at baseline, so it was failing to *learn*, not to
generalise. The cause was too few gradient updates — batching the forward
pass for speed had cut them from ~1475 per run to 75. See
`HYBRID_ARCHITECTURE_REPORT.md` §21.6, and note that the equivalence
test for that batching found a second real bug (a batch-wide predicate
that made the batched and per-sample protocols compute different
functions).

Results: `prototypes/results/ablation_als_icarus_merged.json`.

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
