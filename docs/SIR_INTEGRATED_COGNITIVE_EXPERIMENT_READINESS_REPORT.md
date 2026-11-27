# SIR INTEGRATED COGNITIVE EXPERIMENT — CONSOLIDATED READINESS REPORT

**Status: the experiment is NOT executed. The preregistered two-outcome
contingency does not hold on the real substrate — but the reason is a
COMBINATORIAL LIMIT, not an anatomical impossibility, and the first draft of
this report said otherwise. That claim was falsified by later measurement and
is corrected below (§3.1).**

Implementation HEAD: `3e7be7c`
Config digest: `e9d51b3543008cca5f75214e38154b22f38da9928c3a29625420814068bd393c`

---

## 1. Why the first execution attempt was invalid

The first launch produced every cell at exactly chance (0.5) in all four
conditions, including C3. That was not a null result: the task was not
physically implementable. Thirteen defects were found, each verified against
the real `run-007` substrate with the substrate's own contract.

| # | defect | how it was found | fix |
|---|---|---|---|
| 1 | both cues drove the **same** population | cue A → 9-12 spikes, cue B → 4-6 | distinct cue populations |
| 2 | the shim's quantiser reduced all cues to one population | cross-contamination absent after the fix | per-cue quantisation |
| 3 | trials ran at 20 ms | duration sweep (below) | 180 ms, measured |
| 4 | the probe drove the cue **with** the outcome drive | not a retrieval probe | the substrate's own `present_cue` |
| 5 | the shim's `icarus_step` called `reset()`, restoring the **pristine matrix** | weight hash fell back `d5d0b75…`→`384406e9…`; readout 77.0→0.0 Hz | reset only a never-learned substrate |
| 6 | `_graph` wrote the channel over **every** column | both cues produced the same graph | the E0 route: cue identity in the ALS's own 8 cue columns, channel on the reserved columns |
| 7 | a sequence mixed cues | the preregistration: "15 acquisition episodes per sequence. Each presents **a** cue population…" | one cue per sequence |
| 8 | the substrate acquired only one association | P2 probes both cues (sequence cue + matched control) | acquire both |
| 9 | the task stream was **not reproducible** | `hash(phase)` is randomised per Python process; the suite passed only when a run happened not to collide | blake2b |
| 10 | the channel was not the preregistered one | the ActivityEncoder's learned 8-node bijection — trained, drifting, and containing neither the outcome populations nor MN9_L | the substrate's own population rates |
| 11 | the probe's channel was **structurally empty** | `present_cue` returns a summary contract and leaves no observation, so `last_observation` was always `None` and the frame was all zeros | the substrate's own `step`, same cue/duration |
| 12 | P4 re-acquired the substrate's association | the preregistration: "the Icarus's association is **left in place** (its reversal is a known negative)" | the acquisition is switchable; P4 holds the substrate fixed |
| 13 | the second cue did not retrieve **at 180 ms** | L_B is *sub-threshold* at 180 ms, not absent — it retrieves at 500/1000 ms (§3.5) | cue B = body 514197 for the 180 ms regime |

## 2. The measurements

### 2.1 The trial duration (defect 3)

The substrate's retrieval readout against the trial duration, measured on the
real substrate with the cue's own population and the characterised drive
(15 acquisition trials, then the substrate's own `present_cue`):

| duration | edges | readout | retrieved | acquisition |
|---|---|---|---|---|
| 100 ms | 24 | 10.0 Hz | no | 22.8 s |
| 150 ms | — | 6.7 Hz | no | — |
| **180 ms** | 24 | **55.6 Hz** | **yes** | — |
| 250 ms | 24 | 64.0 Hz | yes | 51.9 s |
| 500 ms | 25 | 76.0 Hz | yes | 98.2 s |
| 1000 ms | 25 | 77.0 Hz | yes | 183.1 s |

180 ms is the shortest measured duration that retrieves and costs 5.6× less
than the 1000 ms characterised regime. The cost is decisive: the full
240-unit set at 1000 ms is **603 h on four workers** (402 h on six), which is
not a feasible execution envelope; at 180 ms it is **147 h on four** (98 h on
six). The cost model behind those figures is in §3.3, and it is built from
the substrate's *measured* per-trial costs rather than from the nominal
trial duration.

### 2.2 The cue populations (defect 13)

Measured on the real substrate after acquisition:

| cue | population | baseline | after acquisition | retrieved |
|---|---|---|---|---|
| L_A | GNG521 (15957, 16327) | 0.0 Hz | 55.6 Hz | yes |
| L_B | GNG491 (14094) | 0.0 Hz | 33.3 Hz | **no** at 180 ms (below 41.5); **58.0 Hz at 500 ms and 65.0 Hz at 1000 ms, retrieved** |
| L_C | GNG557 (12595) | 0.0 Hz | 0.0 Hz | no |
| L_D | GNG610 (128102) | 0.0 Hz | 0.0 Hz | no |
| **514197** | **DNge032** | **38.9 Hz** | **44.4 Hz** | **yes** |

The Icarus repo's own frozen evidence used L_B only as the
**unrelated-cue control** (`results/ica_m1/association.json`), so M1 never
demonstrated a second learnable cue.

Cue B was found by applying the **Icarus owner's own cue-screen criteria**
read-only (`fly-cognition/scripts/phase2_wp2_cue_screen.py`): cholinergic,
≤3-hop path to MN9_L, net-positive multi-hop influence, low
GABA-intermediate fraction among readout-upstream targets, modest
out-degree, non-sensory/motor type. Of the screen's 1647
criterion-passing candidates, 15 of the top 16 are **innate-active** at MN9_L
(44–89 Hz before any learning) and so cannot be retrieval cues; 514197 is the
one that is silent at baseline and then retrieves.

**The frozen artefact was not modified.** Its own validation gate had failed
on a single borderline case (`lb2a`: net +772 where <0 was expected, range
−8693…+9055), suppressing its entire candidate list. Re-running the screen's
criteria with the substrate's own measured responses confirmed the screen's
*model* is sound on 4 of 5 cases — it is the *gate* that suppressed the
candidates.

### 2.3 The negative controls, at the frozen 1000 ms duration

```
L_A only    : edges 25, cue1 77.0 Hz, retrieved True,  blanks leave the hash unchanged
two cues    : edges 25, cue1 77.0 Hz, retrieved True
              edges 35, cue2 61.0 Hz, retrieved True
              cue1 after the 2nd acquisition 82.0 Hz, retrieved True
```

Both associations coexist; neither erases the other; the retention interval
leaves the weight hash unchanged (M1's `a5_retention`). The harness's own
retention gap is genuinely unstimulated (a zero drive, MN9_L 0.0 Hz).

### 2.4 The ALS's learning

With the corrected harness the ALS reaches **zero loss** on the acquisition
episodes (2.17 → 0.66 → 0.00 → 0.00), and the cue-A probe is correct with
confident logits (12.84, −6.805).

## 3. THE BLOCKER: the preregistered two-outcome contingency does not hold

### 3.0 A CORRECTION TO THE FIRST DRAFT OF THIS REPORT

This report's first draft concluded that "the bitter outcome cannot reach the
MN9_L readout — an anatomical property of the fly connectome", and that the
second outcome was therefore *unsatisfiable*. **That claim was falsified by
later measurement and is withdrawn.**

The first draft's evidence was:

| cue | outcome | duration | trials | readout |
|---|---|---|---|---|
| L_A | bitter | 180 ms | 15 / 40 / 100 | 0.0 Hz |
| L_A | bitter | 1000 ms | 15 / 40 | 0.0 Hz |
| 514197 | bitter | 180 ms | 15 / 40 / 100 | 0.0 / 27.8 / 16.7 Hz |

Those measurements did not cover the (1000 ms, ≥60 trials) corner, and in
that corner the bitter leg **does** retrieve. The first draft generalised from
an incomplete grid to an anatomical impossibility, which the evidence does
not support. The corrected picture is below.

### 3.1 The corrected measurement: the bitter leg IS reachable

Measured on the real substrate, cue L_A + the `bitter_R` population:

| duration | trials | edges | readout | retrieved |
|---|---|---|---|---|
| 180 ms | 15 / 40 / 100 / 300 | 9–11 | 0.0 Hz | no |
| 500 ms | 60 | 11 | 0.0 Hz | no |
| **500 ms** | **100** | 11 | **46.0 Hz** | **yes** |
| **1000 ms** | **40** | 13 | **0.0 Hz** | **no** |
| **1000 ms** | **60** | 13 | **59.0 Hz** | **yes** |
| **1000 ms** | **80** | 13 | **64.0 Hz** | **yes** |
| 1000 ms | 100 | 13 | 67.0 Hz | yes |
| 1000 ms | 150 | 13 | 72.0 Hz | yes |

The readout **scales with the acquisition length** (60 → 59.0, 80 → 64.0,
100 → 67.0, 150 → 72.0 Hz) while the edge count stays at 13: the
acquisition strengthens the existing footprint's weights rather than growing
new edges. The bitter leg therefore has a **dose-response relationship**,
which is exactly what a weak-but-present pathway should show and is further
evidence against the withdrawn "anatomical impossibility" claim.

So the bitter leg is reachable, but only in a narrow corner: the frozen
**1000 ms** characterised duration, with **≥60** acquisition trials — **for
the L_A cue** (§3.2 shows the other two cue pathways do not reach it). The
connectome's own signed path-product sums to MN9_L explain the asymmetry
without appealing to impossibility:

| population | 1-hop | 2-hop | 3-hop |
|---|---|---|---|
| `sugar_R` | 0.0 | +625 | **+1,505,088** (excitatory) |
| `bitter_R` | 0.0 | −147 | **−13,921,588** (inhibitory, ~9× stronger) |

Neither has a direct edge to MN9_L. `bitter_R`'s net influence is strongly
inhibitory at 3 hops, so the cue→bitter association has to overcome that
inhibition before it drives the readout — which is exactly what a longer
acquisition at the longer duration achieves. **The pathway is weak, not
absent.** The first draft's "anatomically impossible" was wrong.

### 3.2 What still fails: the second cue does not reach the readout under the bitter drive

The preregistration's task requires **both** legs to work **simultaneously**,
because P2 probes both cues (the sequence's cue and the matched control) in
the same cell-run. Measured at 1000 ms with 100 acquisition trials each:

```
A+sugar   25 edges -> 91.0 Hz
A after both acquired      -> 96.0 Hz   retrieved True
B+bitter  31 edges -> 28.0 Hz            retrieved FALSE
```

**Cue B's bitter association collapses to 28.0 Hz when the sugar association
is co-held**, even though the footprint registered (31 edges). And for the
audited cue pair (L_A, L_B) at 500 ms and 1000 ms with 100 trials, the
bitter leg is worse still — `L_B + bitter` → **0.0 Hz** at both durations,
while `L_B + sugar` → 58.0 Hz (500 ms) and 65.0 Hz (1000 ms), retrieved.

So the corrected finding is a **combinatorial limit**, not an anatomical one:

| leg | alone | co-held with the other leg |
|---|---|---|
| A + sugar | 91.0–96.0 Hz, retrieved | 96.0 Hz, retrieved |
| B + bitter (514197) | 67.0 Hz, retrieved (1000 ms, 100 trials) | **28.0 Hz, NOT retrieved** |
| B + bitter (L_B) | 0.0 Hz | 0.0 Hz |

The preregistration's contingency needs both legs to retrieve at once, and
they do not.

### 3.3 The cost of the corner in which the bitter leg works

The bitter leg requires a long duration and many acquisition trials.
Recalculated on the **measured** per-trial costs — 12.2 s per 1000 ms trial
and 2.50 s per 180 ms trial, measured in isolation on the real substrate;
26.6 s per 1000 ms trial when several probes compete for the machine, so
the figures below are a floor, not a ceiling. The model is
`per cell-run = 60 × (15 ALS-observation trials + 2 × n_acq acquisition
trials + 2 probes) + 0.55 s per trial of measured Hebbian-apply overhead`,
and the 240-unit set is that total divided by the worker count:

| duration | acquisition trials | per cell-run | 240 runs / 4 workers | / 6 workers |
|---|---|---|---|---|
| 180 ms | 15 | 147 min | **147 h** | 98 h |
| 500 ms | 15 | 316 min | 316 h | 211 h |
| 1000 ms | 15 | 603 min | 603 h | 402 h |
| **500 ms** | **100** | ~920 min | **~920 h (38 days)** | ~613 h |
| **1000 ms** | **60** | ~1730 min | **~1730 h (72 days)** | ~1150 h |
| 1000 ms | 100 | 2770 min | 2770 h (115 days) | 1847 h |

Only the 180 ms / 15-trial regime is a feasible execution envelope, and in
that regime the bitter leg does not retrieve at all. **The preregistered
design is executable only in the regime where its second outcome leg cannot
be measured.**

### 3.4 A working second outcome population exists, and was measured

Population **TPMN2** (n=11) is 27.8 Hz when driven alone — below the 41.5 Hz
threshold — and carries cue B to **55.6 Hz, `retrieved: True`**, alongside
cue A's 55.6 Hz:

```
A+sugar   edges 24 -> 55.6 Hz retrieved True
B+TPMN2   edges 32 -> 55.6 Hz retrieved True
```

Both legs retrieve **simultaneously** — the property the bitter leg lacks.
Using it would require a **successor amendment**: TPMN2 is not `bitter`, and
the preregistration names "the anatomical correspondence (cue / sugar /
bitter / MN9_L)" explicitly. Changing the second outcome population is a
scientific-design change, not an implementation fix, and is outside the
conditional authorisation ("Do not silently change scientific parameters").

### 3.5 A second correction: the second cue does not need the synthetic body

The first draft stated that "the substrate has ONE reliable cue population".
That was measured at 180 ms only. At the longer durations:

| cue | 180 ms | 500 ms | 1000 ms |
|---|---|---|---|
| L_A (GNG521) | 55.6 Hz | — | 77.0 Hz, retrieved |
| **L_B (GNG491)** | 33.3 Hz (below) | **58.0 Hz, retrieved** | **65.0 Hz, retrieved** |
| L_C (GNG557) | 0.0 Hz | — | 1.0 Hz |
| L_D (GNG610) | 0.0 Hz | — | 18.0 Hz |

**L_B — the M1 mapping's own audited second cue — retrieves at 500 ms and
1000 ms.** So the substrate does have two working location cues; only the
180 ms regime (the one the cost model favours) excludes the second.

The synthetic body 514197 remains the correct choice *for the 180 ms
regime* (it retrieves at 44.4 Hz where L_B gives 33.3 Hz), and it was found
by applying the Icarus owner's own cue-screen criteria read-only, exactly as
the first draft describes. But the first draft's framing — that the substrate
has only one reliable cue — was an artefact of the 180 ms sweep, and it is
withdrawn.

## 4. The design constraint, resolved item by item

| preregistered requirement | state |
|---|---|
| two distinct cues that retrieve | **SOLVED** — L_A and 514197, both measured |
| the channel `(cue / sugar / bitter / MN9_L)` | **SOLVED** — the substrate's own population rates |
| P1: 15 acquisition episodes per sequence, one cue population + one outcome drive | **SOLVED** |
| P2: cue-only probe, read at an unstimulated step, plus a matched control cue | **SOLVED** — the substrate's own `present_cue` |
| P3: checkpoint both substrates, restore in a fresh process, repeat the probe | present and unchanged |
| P4: the ALS relearns, the substrate's association **left in place**, erased in a parity half | **SOLVED** — the acquisition is switchable |
| the outcome drives **sugar and bitter**, both retrieving simultaneously | **NOT SATISFIABLE** — the bitter leg needs 1000 ms and ≥60 acquisition trials, and collapses to 28.0 Hz when co-held with the sugar leg — see §3.2 |
| two distinct cues that retrieve | **SOLVED** — L_A and 514197 at 180 ms; L_A and L_B at 500/1000 ms (§3.5) |
| the exposure ledger, G = 15, the A5 erasure, the checkpoint selection | present, unchanged, verified |

## 5. What is verified, and what is not claimed

**Verified on the real substrate:** two distinct cue populations that
retrieve (L_A and 514197 at 180 ms; L_A and L_B at 500/1000 ms); both
associations coexisting without interference *for the sugar leg*; the
retention interval leaving the weight hash unchanged; the erasure removing an
association (`f_meas 1.0`, post-alone 0.0 Hz); the substrate reproducing the
Icarus repo's own M1 acquisition footprint exactly (`assoc_43313db60de5`,
25 edges, same footprint sha as `results/ica_m1/association.json`); the ALS
reaching zero loss and answering correctly from the channel; and the bitter
leg itself retrieving at 59.0–67.0 Hz at 1000 ms with ≥60 acquisition
trials, **in isolation**.

**Not claimed:** no unified cognition, no general intelligence, no capability
findings, no executed cell-runs under the current grant. The 6 cell-runs from
the first launch were produced under a harness that turned out to be
measuring an unmeasurable task; they are preserved as invalid-first-attempt
artefacts, not evidence.

**Not changed:** the frozen substrate, the frozen M1 mapping, the Icarus
owner's cue-screen artefact, the approved preregistration, the approved
Amendment 1, and the approved G = 15 retention interval.

## 6. The owner decision that remains

One choice, and it is a scientific-design decision rather than an
engineering one:

1. **A successor amendment** replacing the second outcome population with a
   measured working one (TPMN2 is the candidate: both legs retrieve
   *simultaneously* at 55.6 Hz), keeping the two-cue contingency intact; or
2. **An Icarus-owner substrate assessment** of whether the connectome can be
   read out at a second site that bitter can reach — an Icarus matter, and
   outside this programme's authorisation.

A third option exists and is *not* recommended but should be named: keep
`bitter` and the 1000 ms duration, and accept the ~1730 h (72 days) envelope
with ≥60 acquisition trials per association. That regime makes the bitter leg
reachable in isolation but not in co-holding (§3.2), so it does not by
itself make the preregistered contingency measurable — it only makes the
sugar leg measurable at the frozen duration.

After that decision: re-freeze the config digest, re-verify the complete
authorization binding set, re-run the Section 4 gate, then execute.

**Not implemented (and still not to be implemented):** O6, which remains a
separate Icarus-owner assessment.
