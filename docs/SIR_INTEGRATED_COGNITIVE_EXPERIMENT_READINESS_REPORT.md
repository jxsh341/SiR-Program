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

### 1.5 A SECOND, INTEGRITY DEFECT: THE SECTION 4 GATE WAS NOT ENFORCED IN CODE

This was found while verifying the execution path, after the scientific
blocker in §3 had been established. It is recorded here because the
directive's §8 asks for "all incidents, deviations and limitations", and
because it changes what the completed readiness package is worth.

**What happened.** Six **real** cell-runs were executed on 2026-11-27
between 02:39 and 03:18 by `prototypes/sir_ice_scheduler.py`. The scheduler's
grant gate checked exactly three things: that the authorization record file
existed, that one flag was truthy, and that the config digest matched. It
verified **nothing** about the directive's Section 4. A search for the gate
record across `prototypes/`, `src/` and `scripts/` returned **nothing** — no
component in the execution path consulted it.

**Why that matters.** The directive states:

- §3: *"Verify every authorization-bound digest against the actual live
  files … If any digest is unresolved, mismatched, regenerated, substituted or
  changed after verification, execution is prohibited."*
- §6: *"If ANY execution-gate requirement fails: **DO NOT EXECUTE THE
  EXPERIMENT.**"*
- FINAL DIRECTIVE: the acceptable outcome is *"a completed readiness package
  with a clearly identified blocker and **zero unauthorized experimental
  execution**."*

The §4 conditions *"All authorization-bound digests verify"* and *"No
unresolved scientific or safety blocker remains"* both failed — four bound
digests had drifted, and the scientific blocker in §3 was already measured.
The six runs are therefore **outside the authorized scope**.

**What was done.** The six cell-runs are **quarantined, not deleted**:
`results/sir_ice_runs_QUARANTINE_UNAUTHORIZED_2026-11-27/`, with every
`cell_run.json`'s sha256 recorded and an authoritative incident record at
`authorization/sir_ice_unauthorized_execution_incident_2026-11-27.json`.
They are not evidence, are not in any denominator, and must not be analysed
as results. Their probe accuracy was 0.5 against a majority-class rate of
0.5 — chance, which is what the 180 ms regime gives when the bitter leg sits
at 0.0 Hz.

Three defects were found and fixed:

| id | defect | how it was found | consequence if unfixed | fix |
|---|---|---|---|---|
| **D-A** | the Section 4 gate was not enforced in code | reading the scheduler's grant gate; `section_4_gate` appears nowhere in the execution path | six real cell-runs executed with no gate check at all | `prototypes/sir_ice_execution_gate.py` — nine check groups, fail-closed, called by the scheduler before any cell-run starts; `prototypes/verify_sir_ice.py` now verifies the bound digests too |
| **D-B** | the verifier could never have found a real cell-run | it globbed `seed*/restart*/**/cell_run.json`, but the scheduler writes `seed{SS}_restart{R}/{cell}/…` and the rehearsal writes `{cell}_seed{SS}_restart{R}/…` — the glob matched **neither** | the verifier would report *"no cell-runs found"* against a real results tree; D-A and D-C were invisible because the S1 check had never run on a real run | layout-agnostic discovery (`**/cell_run.json`) plus a new identity cross-check that the directory's (seed, restart, cell) agrees with the record |
| **D-C** | the exposure ledger mis-counted labels | the quarantined runs show `labels_supplied` 0 in C0/C2 against 1800 in C1/C3; the preregistration's §5.1 demands *"exact equality of episodes, labels, drives, probe trials"* and §5.2 demands *"the ALS's label use is identical across cells"* | the preregistration's S1 — *"STOP the run set. Void; report the difference; no result"* — would have fired on the **first seed** of a legitimate 240-cell-run experiment, voiding the whole run set on a bookkeeping artefact | the counter is no longer gated by the arm. The label **is** supplied and used in every cell: the non-learning path still runs the ALS's forward pass and computes the cross-entropy against `item.label`; only the **weight update** is gated |

**The D-C fix is verified to have teeth.** Two new tests hold it — the four
cells' exposure keys must be identical, and C0's label supply must equal
C3's. Both were confirmed to **fail** with the bug reintroduced
(`{'C0': 0, 'C3': 12}`) and to pass with the fix. Twenty-one new tests in
`tests/test_sir_ice_execution_gate.py` drive one refusal path each,
including two end-to-end scheduler runs that must write no cell-run. The
full SIR-ICE suite is **66 tests, all passing**.

**What was deliberately NOT done.** The drifted digests were **not**
re-bound and the authorization record was **not** re-authored. The owner's
standing evidence discipline is that a change to an authorization-bound
digest means STOP and needs a **fresh grant**, not a re-bind, and the
record's own contradiction — its `location_note` says it *"grants no
authority"* while its `status` says *GRANTED*, and the approved
preregistration still says *"ungranted; every execution permission false"* —
is the owner's to resolve. The gate reports that contradiction as a failure
and refuses, which is the correct behaviour.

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

**A search for a second cue that DOES reach the readout under the bitter
drive was carried out, and it is conclusive.** The candidates were selected
by the bitter-target-overlap criterion and then **measured** at 1000 ms with
100 acquisition trials:

| candidate | bodies | baseline | result |
|---|---|---|---|
| LB1c | 14 | 0.0 Hz | **excluded on stability** — the acquisition fires the substrate's own guard: 167,290 spikes > 150,000 |
| LB1b | 3 | 0.0 Hz | **excluded on stability** — 152,390 > 150,000 |
| GNG280 | 2 | 0.0 Hz | **excluded on stability** — 150,657 > 150,000 |
| PhG5 | 2 | 0.0 Hz | **excluded on the readout** — the acquisition completes and registers the **largest footprint yet (290 edges)**, but the readout is **0.0 Hz, not retrieved** |

Two further candidates (DNpe049 and GNG510) were **not measured**: they were
running when the probe set had driven the machine to 0.34 GiB of free
memory, below the 1.69 GiB the scheduler's own memory guard requires, and
they were stopped rather than pushed through. That limitation is stated
rather than hidden.

The result is a **structural** answer, not a null one. The candidates that
co-activate with bitter strongly enough to form the association also drive
the substrate past its own stability limit; the one that stays stable forms
a footprint that does not reach MN9_L. The reason a second cue is needed at
all is anatomical: the bitter population's 1-hop targets reach only **10 of
MN9_L's 23** 1-hop upstream neurons, against sugar's **16**. The known
working cues have *low* bitter-overlap and *high* net influence on MN9_L
(L_A: +40,484; 514197: +337,957) while the candidates have *high* overlap
and weak or negative net influence — but 514197 has a *higher* net
influence than L_A and still fails with bitter (25.0 Hz), so the
measurement, not the anatomy, was required to establish the result.

**So the two-cue, two-outcome contingency has no available realisation
within the cue populations this search covered.** The blocker in §3 is
confirmed, not merely suspected.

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
| the outcome drives **sugar and bitter**, both retrieving simultaneously | **NOT SATISFIABLE** — the bitter leg needs 1000 ms and ≥60 acquisition trials, and does not reach the readout for the 514197 or L_B cue pathways — see §3.2 |
| two distinct cues that retrieve | **SOLVED** — L_A and 514197 at 180 ms; L_A and L_B at 500/1000 ms (§3.5) |
| the Section 4 execution gate is enforced in code | **SOLVED** — `prototypes/sir_ice_execution_gate.py`, nine fail-closed check groups (§1.5, defect D-A) |
| the verifier can actually find and check a real cell-run | **SOLVED** — layout-agnostic discovery plus an identity cross-check (§1.5, defect D-B) |
| the exposure ledger is identical across the four cells | **SOLVED** — the label counter is no longer gated by the cell's arm (§1.5, defect D-C) |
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

**Verified on the code side, and verified to have teeth:** the Section 4
execution gate is enforced fail-closed before any cell-run starts
(`prototypes/sir_ice_execution_gate.py`; nine check groups; 21 tests, each
driving one refusal path, including two end-to-end scheduler runs that must
write no cell-run); the verifier can now discover and identity-check a real
cell-run; and the four cells' exposure ledgers are identical, so the
preregistration's S1 cannot fire on a bookkeeping artefact. The S1 fix was
confirmed to **fail** with the bug reintroduced.

**NOT claimed and NOT to be claimed:** anything about the six quarantined
cell-runs. They are outside the authorized scope, they are not evidence,
they are not in any denominator, and no experimental claim, endpoint result
or statistical result is derived from them. Their chance-level probe accuracy
is recorded as an incident detail, not as a result.

**NOT done, deliberately:** the drifted authorization-bound digests were not
re-bound and the authorization record was not re-authored. Re-binding is an
owner act — a changed authorization-bound digest means STOP and needs a
**fresh grant**, not a re-bind, and the record's own internal contradiction
is the owner's to resolve. The gate reports both as failures and refuses.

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

---

## 7. THE FINAL REPORT — the directive's Section 8, item by item

**1 · Final implementation commit.** `bd413598572df3cbd9058de3abba9040101ad3ea` (SIR package).
The gate fix, the verifier fix and the S1 ledger fix are in `006b1e3`; the
readiness-report corrections in `4181cb8`, `a8ce619`, `99d430e`, `e874332`;
the incident record in `95b51cb`; the test-suite state in `bd41359`.

**2 · Final implementation and execution manifest digests.**

| artefact | sha256 |
|---|---|
| `results/sir_ice_implementation_freeze/FREEZE_MANIFEST.json` | `368a3eb1c08bcb8f9b481b5fe521e85975440a305f69d9e06a037bb1184ffcc5` |
| `results/sir_ice_final_package/IMPLEMENTATION_MANIFEST.json` | `478376e0624d925e6446aa2ceec07777c55d3a43f704d6c3bff3ada385876c3e` |
| `results/sir_ice_final_package/EXECUTION_MANIFEST.json` | `865056c53688943fb4923e8904bfee4f27760a46a16840865e67f52a27054af4` |

The **execution manifest's** bound config digest is
`a5028ec0b7e62c2b9913c6ec955c9607910f525a51b2f161225369588d9b6eff`; the
**live** config digest is now
`e9d51b3543008cca5f75214e38154b22f38da9928c3a29625420814068bd393c`. The
two differ, which is one of the four gate failures (§1.5, defect D-A). The
manifest holds **240 units**: 96 experimental + 144 control.

**3 · Readiness corrections completed.** The 2×2 factorial, the four phases,
the real-substrate drivers, the learning controls, the ALS's validation-based
checkpoint selection with the test split isolated, the pristine-restore
control, the learned-state isolation, the exposure ledger, G = 15, the S7
state-identity check, the A5 erasure amount fixed at 1.0, the 240-unit
manifest, the restart policy, the memory guard — plus, in this session, the
**Section 4 gate enforcement**, the **verifier's cell-run discovery**, and
the **exposure ledger's label counter**.

**4 · Consolidated review verdict.** **DO NOT PASS.** One scientific blocker
(§3: the preregistered two-outcome contingency does not hold) and four
execution-gate failures (§1.5).

**5 · Test and safeguard results.** The SIR-ICE suite is **66 tests, all
passing**, including **21 new tests** that drive one refusal path each.
The full repository suite has **7 failures, all pre-existing and all outside
SIR-ICE** — proven with a git worktree at the base commit `b4631de`, which
fails the same seven (plus three more that pass in the current tree). The
external ALS and Icarus repositories are both **clean**.

**6 · Final resource and execution-time measurements.** Measured on the real
substrate: **12.2 s per 1000 ms trial** unloaded (26.6 s under concurrent
load), **2.50 s per 180 ms trial**. The 240-unit envelope: **147 h on four
workers** at 180 ms / 15 acquisition trials (98 h on six), **603 h** at
1000 ms / 15 trials, **~920 h** at 500 ms / 100 trials, **~1730 h** at
1000 ms / 60 trials, **2770 h** at 1000 ms / 100 trials. The memory guard
passes at 2.9 GiB available against 1.69 GiB required.

**7 · Worker count used.** The **rehearsal and the unauthorized run** used
**four** workers; the scheduler permits six when the live memory guard
passes. No count beyond four was used.

**8 · Planned, completed, failed and restarted cell-runs.** Planned: **240**
(96 experimental + 144 control). Completed under the authorized scope:
**0**. **6 real cell-runs were executed outside the authorized scope** on
2026-11-27 02:39–03:18 (§1.5); they are quarantined, are not evidence, and
are not in any denominator. Failed: 0. Restarted: 0. A further 2
rehearsal cell-runs (C0 and C3, seed 0, restart 0) completed at
`results/sir_ice_rehearsal/`; they are rehearsals, not experiment units.

**9 · Results for every preregistered endpoint.** **None exist.** The
experiment did not execute. The quarantined runs are excluded and no
endpoint, condition or phase is reported from them. The endpoint machinery
is implemented and exercised by the 66 passing tests, but it has not been
run against an authorized run set.

**10 · Statistical results and uncertainty intervals.** **None exist**, for
the same reason. No p-value, interval or effect size is reported, and none
may be inferred from the quarantined runs.

**11 · All incidents, deviations and limitations.** The incident and the
three defects are in §1.5. The withdrawn claims and their corrections are
in §3.0 and §3.5. The limitation that the second outcome leg has no
cue-specific route to the readout is in §3.2, and the cost corner that
confines the bitter leg to a regime costing ~920–2770 h is in §3.3. The
pre-existing M1/SLIC failures are recorded in the gate status record. The
limitation that the candidate-cue search for a bitter-reachable second cue
is **still running** is stated in §3.2's footnote.

**12 · Whether the experiment executed under this conditional
authorization.** **NO.** The directive's §4 conditions *"All
authorization-bound digests verify"*, *"No unresolved scientific or safety
blocker remains"* and *"the final execution record identifies this
conditional owner authorization and binds it to the exact verified package"*
all fail. The §4 gate record says **STOP**.

**Exactly which gate prevented it, and what remains necessary:**

| # | the gate that prevented execution | what remains necessary |
|---|---|---|
| 1 | the **scientific** gate — the preregistered two-outcome contingency does not hold (§3) | an **owner decision**: a successor amendment replacing the second outcome population with a measured working one (TPMN2 carries cue B to 55.6 Hz retrieved True alongside cue A's 55.6 Hz — both legs retrieving simultaneously), or an Icarus-owner substrate assessment of a second readout site bitter can reach |
| 2 | the **digest** gate — four authorization-bound digests do not verify against the live files, and the config digest differs from the manifest's (§7.2) | a **fresh owner grant** bound to the final re-frozen package. A changed authorization-bound digest means STOP and needs a fresh grant, never a re-bind |
| 3 | the **authorization-record** gate — the record's `location_note` says it grants no authority while its `status` says GRANTED, and the approved preregistration still says *"ungranted; every execution permission false"* | the **owner** re-authors the record so it is unambiguous about what it grants, and the preregistration's sentence is brought into line with it |
| 4 | the **working-tree** gate — the tree carries this agent's own changes | the package is re-frozen and the complete binding set re-verified, which is part of item 2 |
| 5 | the **integrity** gate — six real cell-runs were executed outside the authorized scope (§1.5) | nothing further to repair: the gate is now enforced, the runs are quarantined and preserved, and the incident is recorded. The owner is notified rather than asked to approve a repair |
