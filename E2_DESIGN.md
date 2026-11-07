# E2 — DESIGN, GROUNDED IN MEASUREMENT

**Status:** design complete, grounded in measured horizons. Not yet built.
**Predecessors:** E0 (frozen), E1 (documented routes).

**The question.** Can the hybrid architecture use information **accumulated
over time** to solve a task that cannot be solved from isolated
observations? The reviewer's formulation: *an object appears, disappears,
and reappears elsewhere — retaining information about previous
observations establishes a relationship across time.*

**The discipline.** The comparison against a **stateless hybrid baseline**
is mandatory. Without it, an improvement could be "more information
arrived" rather than "the information was *retained*". A carefully
designed experiment that produces a convincing null is preferred to an
impressive result that cannot distinguish temporal learning from
information leakage.

---

## 1. What had to be measured before designing anything

The task's gap length is not a free parameter. Three horizons decide
whether the experiment is possible at all, and none of them had been
measured on the real substrate.

### 1.1 The substrate's fast state carries, and it is history-specific

`prototypes/e2_memory_horizons.py`, on the real 40,290-neuron substrate.
A population is stimulated for 20 ms at 1000 Hz; then the substrate runs
with **no stimulation** and the residual activity is counted.

| gap (ms) | history = sugar → residual (sugar / bitter) | history = bitter → residual (sugar / bitter) |
|---|---|---|
| 0 | 0 / 0 | 0 / 0 |
| 2 | 3 / 0 | 0 / 1 |
| 5 | 4 / 0 | 0 / 3 |
| 10 | 4 / 0 | 0 / 4 |
| 20 | 4 / 0 | 0 / 10 |
| 50 | 4 / 0 | 0 / 32 |
| 100 | 4 / 0 | 0 / 68 |
| 500 | 4 / 0 | 0 / 364 |

And with an explicit no-history control:

| gap (ms) | history sugar | history bitter | history none |
|---|---|---|---|
| 2 | s=2, b=0 | s=0, b=1 | s=0, b=0 |
| 5 | s=2, b=0 | s=0, b=2 | s=0, b=0 |
| 10 | s=2, b=0 | s=0, b=3 | s=0, b=0 |
| 20 | s=2, b=0 | s=0, b=12 | s=0, b=0 |

**Three findings, all load-bearing:**

1. The retained state is **population-specific**: stimulating sugar leaves
   residual in the sugar population and **zero** in bitter, and vice
   versa. The substrate's state therefore encodes **what happened**, not
   merely that something happened.
2. The carry **does not decay**. The bitter signature *grows* with the
   gap (1 → 364 spikes over 500 ms) — the bitter GRN is recurrently
   self-sustaining. The sugar signature saturates at 4 (a short tail).
3. The carry is **absent with no history** (0 / 0 everywhere). So a
   residual is evidence of a specific history, not a constant artefact.

This is a much longer horizon than `tau_syn = 5 ms` suggests, because the
retained quantity is the populations' own recurrent activity, not a
synaptic trace.

### 1.2 The ALS's own memory is short — and that is what makes the task work

The real ALS's state was fed a value, then *N* blank steps, then a
probe. The dependence of the final logits on the original value:

| blank steps | max abs logit dependence on the first value |
|---|---|
| 0 | 0.378924 |
| 1 | 0.306753 |
| 2 | 0.225829 |
| 4 | 0.107963 |
| 8 | 0.027379 |
| 16 | 0.006801 |
| 32 | **0.000627** |

The ALS's memory decays geometrically and is **effectively gone by 16
blank steps** (0.0068) and negligible by 32 (0.0006).

**This is the asymmetry E2 depends on:** the substrate's retained state
survives arbitrarily long gaps; the ALS's does not.

### 1.3 The residual also encodes the drive RATE

Stimulating the sugar population at different rates, then reading the
residual:

| drive (Hz) | gap 20 ms → residual sugar | gap 100 ms → residual sugar |
|---|---|---|
| 250 | 0 | 0 |
| 500 | 0 | 0 |
| 1000 | 2 | 2 |
| 2000 | 4 | 4 |

The residual's magnitude is graded in the drive rate, so an identity
could be encoded continuously rather than categorically. The task uses
the **categorical** encoding (§2.3), because a clean separation and a
clean no-history control matter more here than resolution.

### 1.4 The plastic carry did NOT engage in this configuration

The substrate was driven with learning armed (a slot-2 "drive" stimulus)
and then probed with an identical no-learning trial:

| history | weights changed | probe spikes (sugar / bitter / total) |
|---|---|---|
| sugar | **False** | 0 / 0 / 459 |
| bitter | **False** | 0 / 0 / 459 |
| none | **False** | 0 / 0 / 459 |

**The weight matrix did not change, and the probe response was identical
for every history.** This is consistent with the substrate's design:
plasticity is eligible on the **cue (slot 1)** pathway, and slot 2 (the
"drive" pathway) is not plastic. A plastic-memory variant of E2 would
have to stimulate the cue slot; that is not the variant this design
uses, because §1.1 already establishes an unbounded, population-specific
horizon without it.

**What this does and does not establish.** It establishes that the
substrate's *weight matrix* is not the carrier of the history in the
configuration measured here. It does **not** establish that the
substrate cannot learn — only that this stimulus slot does not trigger
it. The programme's separate verification that plasticity is genuinely
applied when the eligible slot is used still stands.

---

## 1bis. SIGNAL QUALITY — the measurement that changed the gap

`prototypes/e2_signal_quality.py`, on the real substrate. The reviewer's
safeguard — growing activity is not growing memory quality — was made
concrete as two measurements.

### 1bis.1 Stability: the two populations behave OPPOSITELY

Residual spikes per 250 ms window after a 20 ms stimulation, over a
4000 ms gap:

| population | window 1 | window 2 | window 3 | window 4 | … | window 16 |
|---|---|---|---|---|---|---|
| sugar | 2734 | 2449 | 1327 | **0** | 0 | 0 |
| bitter | 4955 | 4970 | 5041 | 5072 | … | 5176 |

**The sugar signature is TRANSIENT — it decays to zero within ~750 ms.**
The bitter signature is self-sustaining and flat (~5000 spikes per
window, no explosion, across 4000 ms).

This overturns the reading of §1.1: the bitter residual's growth is not
"memory getting stronger", it is a self-sustaining population that never
switches off. The sugar residual, the only one that decays, is gone
within about a second.

### 1bis.2 Discriminability: perfect at every gap tested

Six trials per history, read at the gap's end, held-out linear probe:

| gap (ms) | probe accuracy | margin | mean total activity (sugar-hist / bitter-hist) |
|---|---|---|---|
| 10 | 1.000 | 1.614 | 323 / 350 |
| 20 | 1.000 | 1.614 | 463 / 532 |
| 50 | 1.000 | 1.614 | 687 / 1103 |
| 100 | 1.000 | 1.614 | 1156 / 2087 |
| 200 | 1.000 | 1.614 | 2129 / 4069 |
| 500 | 1.000 | 1.614 | 4238 / 10093 |
| 1000 | 1.000 | 1.614 | 5788 / 20130 |

The histories remain **perfectly separable at every gap tested**, so the
signal is discriminative and not merely present. The margin is constant
because both the separation and the spread scale with the gap.

### 1bis.3 The gap is a MEASURED compromise, and the window is narrow

Two measured constraints now bound the gap, and they **point in opposite
directions**:

- the ALS's own memory must have decayed → the gap should be **≥ 16
  blank steps** (measured: 0.0068 at 16, 0.0006 at 32);
- the sugar signature must still be alive → the gap must be **≤ ~750 ms**
  (measured: the sugar residual is zero from the fourth 250 ms window).

At 50 ms per ALS step those conflict: 16 steps is 800 ms, which is past
the sugar signature's death.

**Chosen: 12 ALS steps = 600 ms.** The sugar residual is still non-zero
(inside its third 250 ms window) and the ALS's logit-level memory of the
first value is ~0.013 — two orders of magnitude below the substrate's
signal.

**This narrowness is itself a finding.** The substrate's retained state
is not a general-purpose memory: one population's signature is
self-sustaining and the other's is transient, so the usable temporal
window is bounded by the *decaying* population. A task needing a longer
delay would need a different encoding, and the experiment must not be
arranged to hide that.

---

## 2. The task

### 2.1 E2-A — "hidden history" (the substrate is the only route)

| step | world | Icarus | ALS's own features |
|---|---|---|---|
| 1 | object **v1** appears | stimulate population(v1) | uninformative |
| 2 … N+1 | object gone | no stimulation (the gap) | uninformative |
| N+2 | object **v2** appears | **no stimulation** — the substrate is *read* | carry **v2** only |

**Label:** `v1 == v2` (was the original the same object?).

The substrate is **read** at the final step with no current stimulation,
so its retained state is **unconfounded**: the activity channel carries
v1's signature and nothing else. The ALS's own features carry v2. The
label requires **both**, and the relation between them is what must be
learned.

- `v1 == v2` → the answer depends on comparing the two channels.
- The label is **not** identifiable from any single observation: v2 alone
  never determines it, and v1 alone never determines it.

### 2.2 E2-B — "visible history" (the substrate's memory vs the ALS's)

Identical, except the ALS's own features at step 1 also carry v1, and
the gap is long enough (≥ 16 blank steps, measured above) for the ALS's
own memory of v1 to be negligible. This variant asks the sharper
question: **is the substrate's longer-horizon state worth more than the
ALS's own?**

### 2.3 Why the encoding is "which population", not "which rate"

Measured: the population-specific residual is clean and large (sugar
→ 2–4 spikes in the sugar node and **zero** in bitter; bitter → 12–364
in the bitter node and zero in sugar), and the no-history control is
zero in both. That separation is what the task needs. Encoding the
identity in the drive *rate* is also possible (§1.3's rate probe) but is
not needed, and a categorical encoding is easier to falsify.

---

## 3. The arms — including the mandatory stateless baseline

| arm | what it is | what it must show |
|---|---|---|
| `als_only` | the ALS with no substrate | at baseline — it never sees v1 |
| **`hybrid_stateful`** | the substrate's state **carried** across the gap | **the result** |
| **`hybrid_stateless`** | **the substrate's state RESET before the final read** — identical information flow, no temporal continuity | **must sit at baseline**; this is the control the reviewer insisted on |
| `hybrid_shuffled_history` | the substrate's history taken from a *different* sequence | at baseline — the gain is not "any history" |
| `hybrid_random` | a scale-matched noise channel | at baseline |

`hybrid_stateless` is the decisive control. It receives exactly the same
information at exactly the same steps; the **only** difference is whether
the substrate's state survived the gap. If `hybrid_stateful` beats
`hybrid_stateless`, the improvement comes from **temporal continuity**,
not from additional information.

A further control, to stop "the substrate was simply more active" from
explaining a difference: `hybrid_stateless` must be matched on the
*amount* of activity it delivers, not only on the schedule.

---

## 4. The protocol

Unchanged from E0/E1, because it must be comparable to them:

- stratified train / validation / test, checkpoint on validation, test
  evaluated once;
- 5 seeds × 2 restarts;
- **paired** per-seed differences with a 95% CI;
- the baseline is the **majority-class rate of the exact test split**,
  never 0.5;
- the identifiability gate runs on the **same evaluation population** as
  the arms;
- every quoted number verified against the stored file by a script.

**Additional gate for E2:** a *probe* must confirm that the label is
unrecoverable from the final step's ALS-own features alone, and
recoverable from (final-step features + the substrate's retained state).
If either fails, the experiment is confounded before it runs.

---

## 5. What E2 can and cannot show

**Can show:** whether the hybrid can use information retained across time
to solve a task that neither the ALS alone nor a stateless hybrid can
solve, with a CI and with the mandatory controls.

**Cannot show:**

- that the integration is *bidirectional* — E4's job;
- that the two systems *learn* together — E3's job;
- anything about general reasoning — E6's job;
- that the substrate's memory is *biologically* faithful beyond what the
  measurements in §1 establish.

**A null is a result.** If `hybrid_stateful` does not beat
`hybrid_stateless`, then on the real substrates the temporal continuity
does not confer the capability the toy substrate suggested, and the
programme's central mechanistic claim must be corrected in place. That
outcome is as publishable as a positive one and must be reported with the
same rigour.

---

## 6. Cost, and what to build first

The stateful substrate costs ~7 ms per 0.1 ms timestep on 40,290
neurons. A sequence is one stimulation step + the gap + one read step;
with a 50 ms ALS step and a 16-step gap, that is ~1700 timesteps
≈ 12 s per sequence. For 120 sequences: **~25 minutes** for the
responses, and the four substrate-dependent arms can share ONE run per
sequence (the stateless answer is obtained by branching the state at the
read step).

Build order:

1. the sequence runner and the response cache (one run per sequence,
   branching the state for the stateless arm);
2. the E2 task generator with the identifiability gate;
3. the five arms on the real ALS through the documented activity port;
4. the verifier, then the report.

**Not to be rushed:** the reviewer asked for a carefully designed
experiment over an impressive one, and the null has to be as credible as
a positive.
