# SiR-ICE: THE CONSOLIDATED COST PROFILE

**Date:** 2026-11-30
**The evidence:** the milestone group's four cells, seed 00 restart 0, on the
real substrates, under the sixth grant, each independently accepted **27/27**.
**The kind of evidence this is:** ENGINEERING EVIDENCE. The scientific
evidence is `cell_run.json`; nothing in this document is a finding about
cognition, and no value here may enter an endpoint or an analysis of the
experiment's hypotheses.

**THE SCOPE OF THE CLAIM:** four cells at one seed, one network, one host, one
worker configuration. **This is a FIRST COST PROFILE, NOT A SCALING LAW.**
Nothing here licenses a projection to another network size, seed or host.

---

## 1. THE HEADLINE: FOUR ASSUMPTIONS OVERTURNED

| Assumption | Measured | Where |
|---|---|---|
| Learning adds substantial runtime | The ALS's learning is **cost-neutral** (−0.5 min on 102.6) | §3 |
| Plasticity explains most of the Icarus's cost | The plasticity is **~9–10% of a trial**; the cost is the **number of trials** | §4 |
| ~1.5× multiplicative scheduling overhead | **1.04× on every cell**, and **additive** (4.1–8.1 min) | §5 |
| The expensive Icarus path is neural computation | The **acquisition protocol** is 48% of the expensive cell — and was invisible | §6 |

---

## 2. THE PER-CELL COST (MEASURED)

The cell's timed work is the sum of the **top-level** stages' inclusive
durations. The stages nest, so the telemetry's own `the_totals` field is not
the cell's cost; it is the sum of every stage and it double-counts.

| cell | the arms | the timed work | the CPU/wall | the peak RSS | the unit's elapsed |
|---|---|---|---|---|---|
| **C0** | neither learns | **102.6 min** | 0.822 | 0.33 GiB | 106.7 min |
| **C1** | the ALS learns | **102.0 min** | 0.823 | 0.36 GiB | 106.1 min |
| **C2** | the Icarus learns | **231.0 min** | 0.865 | 0.39 GiB | 239.1 min |
| **C3** | both learn | **201.2 min** | 0.912 | 0.42 GiB | 208.8 min |

**VALIDATION BY AN INDEPENDENT CLOCK.** The resource samples' `perf_counter`
knows nothing about the stages. It agrees with the stage arithmetic to within
3.4–3.8% on every cell (0.962, 0.962, 0.966, 0.964).

---

## 3. THE ALS'S LEARNING IS COST-NEUTRAL, AND WHY

| | C0 | C1 |
|---|---|---|
| the substrate trials | 1800 | **1080** |
| the per-trial cost | 3.202 s | 3.157 s |
| the ALS's optimiser steps | 0 | 48, at 48.724 s each = 39.0 min |
| the trials the ALS **did not run** | — | 720 = **38.4 min** |
| **the cell's timed work** | **102.6 min** | **102.0 min** |

The ALS's plasticity costs 39.0 minutes and is paid for, to within half a
minute, by the 720 substrate trials its episode structure does not run.
**A LEARNING CELL CAN BE CHEAPER THAN A NON-LEARNING ONE, AND A PER-CALL
COST MEASURED WITHOUT THE CALL COUNT SAYS NOTHING.**

---

## 4. THE ICARUS'S PLASTICITY IS NOT THE EXPENSE — THE TRIAL COUNT IS

**THE PAIRED ARMED/DISARMED PROBE** (the substrate's own contract: `step` is
"pure simulation, no plasticity"; `run_trial` adds the armed plasticity; the
same drive, the same seed, the same pristine state):

| | measured |
|---|---|
| the simulation | **2.133 s per trial** |
| the simulation + plasticity | **2.349 s per trial** |
| **the plasticity's cost** | **0.217 s per trial — 9.2% of the learning trial** |

The telemetry's independent estimate agrees: the C0→C2 presentation trial goes
from 3.202 s to 3.704 s, **+15.7%** — the same effect, larger because the
cell's trials run under contention and as the network learns more.

**THE EXPENSE IS THE ACQUISITION PROTOCOL.** The substrate's `acquire()` runs
**15 extra trials per sequence — 1800 in the cell.** That is why C2 costs
2.25× C0: **the substrate's work is doubled, not made more expensive per
trial.**

---

## 5. THE OVERHEAD IS ADDITIVE, NOT MULTIPLICATIVE

| cell | the timed work | the unit's elapsed | the un-timed part | the factor |
|---|---|---|---|---|
| C0 | 102.6 min | 106.7 min | 4.1 min | 1.04× |
| C1 | 102.0 min | 106.1 min | 4.1 min | 1.04× |
| C2 | 231.0 min | 239.1 min | 8.1 min | 1.04× |
| C3 | 201.2 min | 208.8 min | 7.6 min | 1.04× |

The un-timed part — the startup, the substrate's build, the pristine
checkpoint, the final verification — is **4–8 minutes whatever the cell
costs**. So the factor is *constant*, not a multiplier that scales with the
cell. **THE 1.5× FIGURE IN THE EARLIER COST MODEL IS NOT SUPPORTED BY THE
MEASUREMENT AND MUST NOT SURVIVE INTO ANY PROJECTION.**

---

## 6. THE ACQUISITION PROTOCOL WAS INVISIBLE, AND THE RESIDUAL FOUND IT

The `acquisition` stage's **exclusive** duration — its inclusive duration
minus its children's — is the time no child stage accounts for:

| cell | the acquisition's exclusive residual |
|---|---|
| C0 | 0.0 min |
| C1 | 0.0 min (the ALS's backward is a timed child) |
| C2 | **111.0 min** |
| C3 | **95.9 min** |

In C0 and C1 every second of the acquisition's time is inside a timed child
stage. In C2 and C3, **the substrate's own acquisition protocol has no stage
of its own.** That residual is the permanent diagnostic: it is computed from
the preserved original telemetry files, and the corrected collector now times
the protocol explicitly, so the residual becomes ~0.

**A PROTOCOL IS NOT MEASURED BY TIMING ITS INVOCATION.**

---

## 7. C3 IS NOT THE SUM OF C1 AND C2 — IT IS CHEAPER

| | |
|---|---|
| the C0 baseline | 102.6 min |
| the Icarus-learning premium (C2 − C0) | +128.4 min |
| the ALS-learning premium (C1 − C0) | −0.5 min |
| the additive prediction for C3 | 230.4 min |
| **the measured C3** | **201.2 min** |
| **the interaction** | **−29.2 min (−12.7%)** |

**THE CLEAN INTERACTION TEST.** The ALS's contribution without the Icarus
learning is −0.5 min; **with** the Icarus learning it is −29.8 min. The two
learning systems **interact**, and the interaction is not additive.

**THE CALL COUNTS, WHICH ARE THE MECHANISM:**

| cell | the substrate trials | the ALS steps | the acquisition's residual |
|---|---|---|---|
| C0 | 1800 | 0 | 0.0 min |
| C1 | **1080** | 48 | 0.0 min |
| C2 | 1800 | 0 | 111.0 min |
| C3 | **1080** | 48 | 95.9 min |

In C3 the ALS's episode structure removes 720 presentation trials **and** the
acquisition protocol is cheaper — and **the per-trial cost also differs**
(C3 3.274 s against C2's 3.704 s), which is **not yet explained by the
measurement**. It is recorded as an open question, not as a finding.

---

## 8. IS THE EXPENSIVE PATH COMPUTE-BOUND OR MEMORY-BOUND?

**COMPUTE-BOUND.** The CPU/wall ratio is 0.822–0.912 and the peak RSS is
0.33–0.42 GiB. The host's memory pressure is high, but the *cells'* footprint
is small. The path is not waiting on memory; it is waiting on the remaining
~10–18% (I/O, serialisation, contention).

---

## 9. THE PROJECTION, AND WHAT IT DOES NOT COVER

**The remaining experimental arm (92 units, 23 per cell class) at three
workers**, using the measured per-cell costs:

```
23 x (106.7 + 106.1 + 239.1 + 208.8) min = 15,196 min of serial work
15,196 / 3 workers = 84.4 h
```

**AT FOUR WORKERS THE WORK-BOUND FLOOR IS 63.3 h — BUT THE PER-CELL COST AT
FOUR WORKERS IS NOT MEASURED.** The milestone ran at three. The prior units'
elapsed times have a wide spread (C0: 70.5–126.2 min), so they do not
establish the contention penalty at four workers either. **THREE WORKERS IS
CHOSEN BECAUSE THAT IS WHERE THE PER-CELL COSTS ARE MEASURED**, and because
the memory guard's per-worker figure (305 MiB) is below the measured peak
(429 MiB), so four workers is the honest ceiling on the available memory, not
a demonstrated improvement.

**WHAT THIS PROJECTION DOES NOT COVER:**
- **THE 144 CONTROL UNITS ARE UNCOSTED.** They have never run. The
  programme's total is **bounded below** by this figure, not stated by it.
- **ONE SEED, ONE HOST, ONE NETWORK.** No other regime is covered.
- The figure assumes the three-worker configuration's per-cell costs hold for
  the whole queue.

---

## 10. THE PROVENANCE

**MEASURED** (read directly from the files): every stage's `wall_s`, `cpu_s`
and `n_calls`; every resource sample's clock and RSS; the file timestamps; the
probe's own timings.

**DERIVED** (computed, with the calculation named): the inclusive duration
(the recorded `wall_s`); the exclusive duration (the inclusive minus the
children's inclusive); the cell's timed work (the top-level stages'
inclusive sum); the CPU/wall ratio; the overhead factor; the interaction (the
measured C3 minus the additive prediction).

**THE INSTRUMENT'S SELF-CHECK.** Every figure this document reports was
produced by an instrument that checks itself against the independent clock
before it reports anything, and that instrument is tested by a **separate
reimplementation** plus a **mutation proof** that flips two checks.

---

## 11. WHAT COMES NEXT, AND WHAT IS NOT YET KNOWN

1. **The acquisition protocol's per-trial cost is unexplained in C3.** C3's
   presentation trials cost 3.274 s against C2's 3.704 s, with the same
   armed plasticity. The measurement establishes the difference; the mechanism
   is not established.
2. **The exclusive residual must go to ~0 in the next Icarus-learning cell.**
   That is the live test of the corrected collector.
3. **The control arm remains uncosted**, and the 500 GB platform target
   remains a separate, longer-term objective.
4. **No optimisation should be funded from this profile alone.** Its largest
   finding is that the *measurement boundary* was wrong, not that a hot
   function is slow.
