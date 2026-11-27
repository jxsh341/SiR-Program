# SIR INTEGRATED COGNITIVE EXPERIMENT — CONSOLIDATED READINESS REPORT

**Status: the experiment is NOT executed. One preregistered parameter is
unsatisfiable on the real substrate, and that is now proven rather than
suspected.**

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
| 13 | the second cue did not retrieve | L_B is *sub-threshold*, not absent | cue B = body 514197 |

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
240-unit set at 1000 ms is ~756 h on four workers (~504 h on six), which is
not a feasible execution envelope; at 180 ms it is 161.4 h on four
(107.6 h on six).

### 2.2 The cue populations (defect 13)

Measured on the real substrate after acquisition:

| cue | population | baseline | after acquisition | retrieved |
|---|---|---|---|---|
| L_A | GNG521 (15957, 16327) | 0.0 Hz | 55.6 Hz | yes |
| L_B | GNG491 (14094) | 0.0 Hz | 33.3 Hz | **no** (below 41.5) |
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

## 3. THE BLOCKER: the preregistration's second outcome is unsatisfiable

The preregistration requires cue–outcome conditioning on "the real
**sugar/bitter** GRN populations", and the outcome drives are the task's two
classes. Measured, isolated, on the real substrate:

| cue | outcome | edges | readout | retrieved |
|---|---|---|---|---|
| L_A | sugar | 24 | 55.6 Hz | **yes** |
| 514197 | sugar | 10 | 44.4 Hz | **yes** |
| L_A | **bitter** | 9 | **0.0 Hz** | **no** |
| 514197 | **bitter** | 5 | **0.0 Hz** | **no** |
| L_A + sugar **and** 514197 + bitter, held together | | | 55.6 / 22.2 Hz | yes / no |

**Every cue→bitter acquisition retrieves nothing.** This is not a
plasticity-strength limit and not a harness defect:

- Both **registered** mechanism arms give 0.0 Hz for every cue→bitter
  acquisition. The LEG2 arm amplifies sugar dramatically (127.8 Hz, 2507
  edges) and bitter stays silent.
- Longer acquisition does not help (15 / 40 / 100 trials: all 0.0 Hz).
- The connectome's own signed path-product sums to MN9_L explain it:

  | population | 1-hop | 2-hop | 3-hop |
  |---|---|---|---|
  | `sugar_R` | 0.0 | +625 | **+1,505,088** (excitatory) |
  | `bitter_R` | 0.0 | −147 | **−13,921,588** (inhibitory, ~9× stronger) |

  Neither population has a direct edge to MN9_L; sugar reaches it through an
  excitatory path and bitter through a net-inhibitory one that is roughly
  nine times stronger.

**The bitter outcome cannot reach the MN9_L readout. This is an anatomical
property of the fly connectome.**

The substrate's one readout cannot therefore carry the contingency's second
class, and the M1 audit already records the limit: "there is ONE MN9_L
readout… it does NOT encode which location."

### A working second outcome exists, and was measured

Population **TPMN2** (n=11) is 27.8 Hz when driven alone — below the 41.5 Hz
threshold — and carries cue B to **55.6 Hz, `retrieved: True`**, alongside
cue A's 55.6 Hz:

```
A+sugar   edges 24 -> 55.6 Hz retrieved True
B+TPMN2   edges 32 -> 55.6 Hz retrieved True
```

Using it would require a **successor amendment**: TPMN2 is not `bitter`, and
the preregistration names "the anatomical correspondence (cue / sugar /
bitter / MN9_L)" explicitly. Changing the second outcome population is a
scientific-design change, not an implementation fix, and is outside the
conditional authorisation ("Do not silently change scientific parameters").

## 4. The design constraint, resolved item by item

| preregistered requirement | state |
|---|---|
| two distinct cues that retrieve | **SOLVED** — L_A and 514197, both measured |
| the channel `(cue / sugar / bitter / MN9_L)` | **SOLVED** — the substrate's own population rates |
| P1: 15 acquisition episodes per sequence, one cue population + one outcome drive | **SOLVED** |
| P2: cue-only probe, read at an unstimulated step, plus a matched control cue | **SOLVED** — the substrate's own `present_cue` |
| P3: checkpoint both substrates, restore in a fresh process, repeat the probe | present and unchanged |
| P4: the ALS relearns, the substrate's association **left in place**, erased in a parity half | **SOLVED** — the acquisition is switchable |
| the outcome drives **sugar and bitter** | **NOT SATISFIABLE** — see §3 |
| the exposure ledger, G = 15, the A5 erasure, the checkpoint selection | present, unchanged, verified |

## 5. What is verified, and what is not claimed

**Verified on the real substrate:** two distinct cue populations that
retrieve; both associations coexisting without interference; the retention
interval leaving the weight hash unchanged; the erasure removing an
association (`f_meas 1.0`, post-alone 0.0 Hz); the substrate reproducing the
Icarus repo's own M1 acquisition footprint exactly (`assoc_43313db60de5`,
25 edges, same footprint sha as `results/ica_m1/association.json`); the ALS
reaching zero loss and answering correctly from the channel.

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
   measured working one (TPMN2 is the candidate), keeping the two-cue
   contingency intact; or
2. **An Icarus-owner substrate assessment** of whether the connectome can be
   read out at a second site that bitter can reach — an Icarus matter, and
   outside this programme's authorisation.

After that decision: re-freeze the config digest, re-verify the complete
authorization binding set, re-run the Section 4 gate, then execute.

**Not implemented (and still not to be implemented):** O6, which remains a
separate Icarus-owner assessment.
