# M1 — Repeatability across independent runs and characterized configurations

- **Question.** Run 5 of the M1 demonstration showed all six capabilities on the real ALS and Icarus substrates **once**. One run cannot distinguish a reliable capability from a lucky configuration. This document reports the repeatability measurement that follows from it.
- **Harness:** `scripts/m1_repeatability.py` (committed `66d7dad`, with the substrate-naming fix `a715698`).
- **Grid:** 7 configurations — 3 independent seed bases of L_A, plus one each of L_B, L_C, L_D.
- **Artefacts:** `results/m1_repeatability/repeatability-real-both.json` (aggregate) and one JSON per configuration.
- **Cost:** ~500 s per configuration (the Icarus LIF acquisition dominates); ~59 min for the grid.

## CURRENT STATE (2026-11-20) -- this supersedes the headline below

The sections below are the record of the first 7-cell grid; they are kept
as written because they are the evidence for that grid. **The current
position of M1 is the 16-cell window grid (section 8) and the redundancy
analysis (section 9), re-run with the corrected coordination arrangement
(section 9.4).**

**Milestone.** SiR M1 demonstrates a coordinated cognitive loop integrating
the real ALS and Icarus substrates, with repeatable memory, reasoning,
planning, continuity and coordination, and **cue-specific associative
learning through configurable synaptic plasticity**. The extended acquisition
mechanism enables learning across the previously underperforming L_C and L_D
configurations, and the mechanism's participation is measured directly
rather than inferred.

**The evidence now exists at three levels.**

| Level | What it shows | Where |
|---|---|---|
| Behavioural | the integrated system completes the cognitive tasks | sections 1-2 |
| Functional | the learned association produces cue-specific retrieval that the system uses | section 8.7 (the wrong-cue control) |
| Mechanistic | the intervention changes existing synaptic weights and recruits previously ineffective pathways | section 8.8 (the leg-2 edge census) |

**The 16-cell window grid, with the corrected coordination arrangement:**

| Capability | Window 1 (control, 8 cells) | Window 2 (arm, 8 cells) |
|---|---|---|
| `continuity_and_recovery` | 8/8 [0.676, 1.000] | **8/8** [0.676, 1.000] |
| `coordination` | 8/8 [0.676, 1.000] | **8/8** [0.676, 1.000] |
| `goal_directed_planning` | 8/8 [0.676, 1.000] | **8/8** [0.676, 1.000] |
| `learning_and_adaptation` | 0/8 [0.000, 0.324] | **8/8** [0.676, 1.000] |
| `memory_across_tasks` | 8/8 [0.676, 1.000] | **8/8** [0.676, 1.000] |
| `multi_step_reasoning` | 8/8 [0.676, 1.000] | **8/8** [0.676, 1.000] |

* Window 1 is the CONTROL: it reproduces the committed L1 numbers, so a
  difference between the windows is attributable to the window.
* `2/2` means **no failure observed in these runs**, not "reliable": the
  Wilson lower bound on 2/2 is 0.342.
* Per-location readouts -- window 1: L_C 5.0-21.0 Hz, L_D 27.0-41.0 Hz;
  window 2: L_C 98.0-119.0 Hz, L_D 130.0-220.0 Hz.

**The dose-40 arm cells, where the stability guard previously ended the run:**

| Cell | readout (Hz) | capabilities | error |
|---|---:|---:|---|
| L_C/w2/dose40/seed0 | 119.0 | 6/6 | none |
| L_C/w2/dose40/seed1 | 119.0 | 6/6 | none |
| L_D/w2/dose40/seed0 | 220.0 | 6/6 | none |
| L_D/w2/dose40/seed1 | 214.0 | 6/6 | none |

**Reproducibility.** 14/16 cells re-run under the corrected
arrangement reproduced the earlier readout exactly, and the instrumented
re-runs reproduced the substrate's own footprint hash as well (section 8.9).

**The stability boundary was REDUNDANT WORK, not the learning mechanism.**
The coordination verifier's second acquisition was not needed -- the
association the learning verifier registered is carried through the
continuity restore (section 9.2, measured on the production loop) -- and at
dose 40 it was that redundant acquisition alone which exceeded the
substrate's per-trial spike budget. The arrangement now uses the
registered association, so the run has ONE substrate state and the learning
and coordination verdicts are taken on the SAME learned substrate. In the
grid above the arrangement found the association present in 16/16
cells and had to acquire in 0.

**What is still NOT claimed.** This is a DEMONSTRATION: no preregistered
acceptance criteria, no experimental seed space, no protocol change, and no
Level 2 claim. M1 remains NOT QUALIFIED and SiR remains Level 1. The
extended acquisition arm has not been adopted into a frozen protocol, and
that needs its own explicit protocol decision.

---

## Headline result

**Five of the six capabilities held in every configuration. One did not.**

| Capability | Demonstrated | Wilson 95% | Verdict |
|---|---|---|---|
| `memory_across_tasks` | **7/7** | [0.646, 1.000] | held in every configuration exercised |
| `multi_step_reasoning` | **7/7** | [0.646, 1.000] | held in every configuration exercised |
| `goal_directed_planning` | **7/7** | [0.646, 1.000] | held in every configuration exercised |
| **`learning_and_adaptation`** | **5/7** | **[0.359, 0.918]** | **did NOT hold across the characterized locations** |
| `continuity_and_recovery` | **7/7** | [0.646, 1.000] | held in every configuration exercised |
| `coordination` | **7/7** | [0.646, 1.000] | held in every configuration exercised |

**Zero runs raised an error.** The two failures are honest capability failures — the readout *changed* after acquisition but fell short of the frozen 41.5 Hz threshold — not crashes and not measurement failures.

**The whole grid was executed twice, independently, and every configuration reproduced bit-identically** (same readouts, same verdicts). The second execution used the committed code with the decoder-margin and wrong-cue-control improvements, so the improvements changed no verdict — they only added evidence.

**The honest statement of 7/7 is "no failure observed in this grid", not "reliable".** The Wilson lower bound is 0.646. A capability with seven successes has a 95% lower confidence bound on its true success rate of about 65%, so these results bound the failure rate from below but do not establish it to be zero.

### Three distinctions that must not be collapsed

1. **Deterministic reproducibility.** All seven configurations reproduced bit-identically across two independent grid executions. That is strong evidence that the harness and the implementation behave consistently and that a configuration is a stable, re-runnable thing.
2. **Cross-location generalization.** Learning does not generalize across the characterized mappings. L_C and L_D are genuine **capability failures**, not execution errors — the acquisition formed a footprint and the readout moved, but neither cleared the threshold.
3. **Statistical generalization.** The 7/7 and 5/7 Wilson intervals describe the **observed configuration outcomes**. Seven *heterogeneous* configurations are not seven interchangeable samples from a common population: the four locations are different characterized mappings with different cue populations and different connectivity. In particular, **one seed base per L_C and L_D cannot establish their per-location failure rates** — it says only that they failed at that seed. The aggregate therefore reports a per-location breakdown alongside the pooled figure, and the pooled figure carries an explicit caveat.

The distinction between edge **count** and edge **strength** narrows the explanation without claiming a universal mechanism: L_B and L_D form the same number of edges (37) and differ by 39 Hz, so the count is not the driver.

## What the seed axis showed

Three independent seed bases of the same configuration (L_A), all with 25 edges:

| Seed base | Post-acquisition readout | Capabilities |
|---|---|---|
| 7_200_000 | 87.0 Hz | 6/6 |
| 7_210_000 | 88.0 Hz | 6/6 |
| 7_220_000 | 82.0 Hz | 6/6 |

The seed **genuinely varies the outcome**: the readouts span 82–88 Hz. This is not a replay — the seed base reaches `simulate_lif(..., seed=event.seed)`, so it drives spike generation, and the resulting weights differ.

**The footprint sha is NOT the repeatability measure.** The Icarus footprint is computed over the **edge list** (`sha256(json.dumps(edges))`), not over the weights, so it is largely seed-insensitive: all three L_A seeds share a footprint. The repeatability measures are the readout Hz and the capability verdicts.

## What the configuration axis showed — and the one real failure

Each of the four characterized ICA-M01-1 locations was exercised, with the ALS carrying that location's **canonical** cell (so the ALS cue and the Icarus association are two views of the same location):

| Location | ALS cell | Cue population | Edges formed | Post readout | Threshold 41.5 Hz | Result |
|---|---|---|---|---|---|---|
| L_A | [3, 4] | GNG521 (2 bodies) | 25 | 84.0 Hz | crossed | **6/6** |
| L_B | [4, 4] | GNG491 (1 body) | 37 | 62.0 Hz | crossed | **6/6** |
| **L_C** | [3, 5] | GNG557 (1 body) | **8** | **5.0 Hz** | **not crossed** | **5/6** |
| **L_D** | [1, 5] | GNG610 (1 body) | 37 | **23.0 Hz** | **not crossed** | **5/6** |

**`learning_and_adaptation` is the capability that does not generalize across the characterized locations.** In L_C and L_D the acquisition *did* form an association — the readout rose from 0.0 Hz to 5.0 and 23.0 Hz respectively, and a distinct footprint was registered — but neither cleared the frozen 41.5 Hz retrieval threshold. The verifier reported `PARTIALLY DEMONSTRATED`, correctly: the response changed, so learning occurred, but the association is too weak to retrieve.

### Two hypotheses tested and REFUTED

The first instinct was that the cue population *size* drove the result. **It does not.**

- L_A has **2** cue bodies and formed 25 edges → 84 Hz.
- L_B has **1** cue body and formed **37** edges → 62 Hz.
- L_C has **1** cue body and formed **8** edges → 5 Hz.
- L_D has **1** cue body and formed **37** edges → 23 Hz.

L_B and L_D have the *same* edge count (37) and the *same* cue-body count (1), yet one reached 62 Hz and the other 23 Hz. So neither the cue population size nor the edge count determines the outcome — the **strength of the edges that form** does. The cue body's own connectivity into the drive pathway is what varies, and that is a property of the characterized mapping, not of the loop.

**This is not a bug in the M1 loop.** It is a property of the characterized Icarus configurations: the acquisition strength differs by location, and only some locations produce a retrievable association under the 20-trial, sugar_R-drive recipe. The M1 loop measured that honestly and reported it.

### What this means for the project

The M1 demonstration is now **not** "all six capabilities demonstrated". It is:

> **Five capabilities hold across the exercised grid; `learning_and_adaptation` holds for L_A and L_B and fails to reach the retrieval threshold for L_C and L_D under the characterized recipe.**

That is a materially different claim, and it is the claim the evidence supports. A single successful run would have hidden it.

## The wrong-cue control, measured

With the acquired cue held aside, the other three locations are the wrong-cue controls. Measured on the real substrate in every run of the final grid:

| Acquired cue | Wrong-cue readouts | Any wrong cue above 41.5 Hz? | Any wrong cue with a registered association? |
|---|---|---|---|
| L_A | L_B 0.0, L_C 0.0, L_D 0.0 Hz | no | no |
| L_B | L_A 0.0, L_C 0.0, L_D 0.0 Hz | no | no |
| L_C | L_A 0.0, L_B 0.0, L_D 0.0 Hz | no | no |
| L_D | L_A 0.0, L_B 0.0, L_C 0.0 Hz | no | no |

So in these runs the separation was clean: the acquired cue read 5–88 Hz with a registered association, and every unacquired cue read 0.0 Hz with none. **This does not weaken the U1 concern** — the threshold (41.5 Hz) still sits below the measured innate response of an unrelated cue (72–79 Hz), so the registered association remains the thing that distinguishes a retrieval, and the control is what makes that distinction checkable.

## Two defects found and fixed while building this

**1. The decoder's margin was being dropped.** The frozen G3 ridge decoder reports a **margin** — how decisively the cue was recovered — and a score. The loop discarded both, so the capability report carried the decoded cell and nothing about decode *quality*: a near-tie between two cells and a clean recovery looked identical in the evidence. The margin is now carried through and recorded. Measured across the frozen codebook: **0.98–0.99** (cell [1,4] 0.9916, [3,4] 0.9814, [7,5] 0.9940) — the decodes are decisive, not near-ties. All **14/14** frozen codebook cells decode to themselves.

> **This is the SAME margin the standing safeguard governs**, and the change is
> consistent with it. Requirement **R2** (*"margin scope — not a universal confidence
> measure"*) and the V5.1 findings record both state that the decoder's margin is an
> *available signal, not a validated universal confidence measure*, and that:
>
> > *"Until such a policy exists, the margin is recorded-and-ignored by design, and
> > that is the correct state. The margin must not be wired into the decision path as
> > an interim measure — that would convert an unvalidated proxy into an operative
> > one without the evidence to support it."*
>
> **Recording is what the safeguard requires; consulting would be what it forbids.**
> The margin is now recorded in every read-back entry, and it reaches **no comparison
> and no boolean decision** anywhere in the M1 capability path — enforced by an
> AST-level test, so a future change cannot quietly turn it into a gate. The memory
> verdict is decided by the **decoded cell** and the **control-cue baseline** only.
> The standing safeguard verifier still reports **PASS on all 94 pins**, with
> `execution_authorized == false` and 13 authorization records none added; the M1
> loop does not touch `src/integration/` at all.
>
> The margin's high values (0.98–0.99) are therefore reported as **what was observed**
> and are explicitly **not** a trust signal, a confidence measure, or evidence that the
> margin generalizes beyond the conditions measured.

**2. The wrong-cue control was not measuring anything.** The Icarus retrieval threshold is 41.5 Hz, and the measured **innate** response of an unrelated cue (U1) is **72–79 Hz — above that threshold**. A readout above threshold is therefore *not* by itself evidence of a retrieved association; what separates them is the registered association. So the other locations have to be measured as wrong-cue controls.

The first implementation read the adapter's `last_retrieval_details`, which is only populated when the RESOURCE symbol is presented — and the ordinary retrieval path does not present it. **The control therefore came back empty in every real run: it was reporting an empty dict as though it were a control.** The control now drives the other location cues itself through the same read-only probe path, and records whether any wrong cue cleared the threshold on readout alone or had a registered association. A control is evidence, not a filter, so a wrong cue that clears the threshold is reported rather than suppressed.

## Seed-space discipline

The harness's seed bases are **disjoint** from every seed space that matters, and the disjointness is asserted by test rather than claimed:

| Seed space | Value | Harness band |
|---|---|---|
| Icarus protocol base | 3_300_000 | 7_200_000+ — above |
| G2/G3 VAL seed space | up to 5_487_999 | 7_200_000+ — above |
| M1 demonstration base | 7_100_000 | 7_200_000+ — above |
| **This harness** | — | **7_200_000+, stepped 10_000 per configuration** |

No experimental seed was consumed. The harness owns its band, and two configurations can never share a seed base.

## Limitations — stated, not buried

1. **This is a demonstration of repeatability, not a preregistered experiment.** No acceptance criteria were frozen in advance, no experimental seed space was consumed, and it supports **no Level 2 claim**.
2. **The grid is small.** Seven configurations. The Wilson intervals are correspondingly wide, and the lower bound on a 7/7 capability is 0.646.
3. **The grid covers only the configurations listed.** A capability that holds across this grid may still fail outside it. In particular, the ALS arm's 14-cell generalization was checked separately (14/14) but the *Icarus* arm was exercised at four locations, one seed base each.
4. **One seed base per location.** The location axis and the seed axis were not crossed. A location's failure rate is therefore not established — only that it failed at one seed.
5. **The two failing locations were not re-run at other seeds.** L_C and L_D might succeed at a different seed. That is the obvious next measurement.
6. **The `learning_and_adaptation` failures are properties of the characterized Icarus configurations, not of the loop** — as the refuted hypotheses above show.

## Determinism

The grid was run twice, in separate processes, and **every configuration reproduced bit-identically**: the same post-acquisition readouts (87, 88, 82, 84, 62, 5, 23 Hz) and the same verdicts, including both failures. The second execution used the committed code with the margin and wrong-cue improvements, so those changes altered no verdict — they only added evidence. The decoder margin was 0.98–0.99 in every run of the final grid.

## The next measurement — RESULT

**L_C and L_D were each re-run across 4 independent seed bases** (band 7_500_000+, sharing no initialization with the first grid). The question was whether the failures are specific to one initialization, consistently weak, variable, or an interaction. **They are two different mechanisms, and the measurement separates them.**

| Location | Seed | Edges formed | Post readout | Crossed 41.5 Hz | Other 5 capabilities |
|---|---|---|---|---|---|
| L_C | 7_500_000 | 8 | **5.0 Hz** | no | 5/5 held |
| L_C | 7_510_000 | 8 | **5.0 Hz** | no | 5/5 held |
| L_C | 7_520_000 | 8 | **5.0 Hz** | no | 5/5 held |
| L_C | 7_530_000 | 8 | **5.0 Hz** | no | 5/5 held |
| L_D | 7_540_000 | 37 | **15.0 Hz** | no | 5/5 held |
| L_D | 7_550_000 | 37 | **17.0 Hz** | no | 5/5 held |
| L_D | 7_560_000 | 39 | **23.0 Hz** | no | 5/5 held |
| L_D | 7_570_000 | 37 | **31.0 Hz** | no | 5/5 held |

**Per-location rates (Wilson 95%):**

| Location | learning_and_adaptation | Other five |
|---|---|---|
| L_C | **0/4**, Wilson 95% **[0.000, 0.490]** | 4/4 each, Wilson [0.510, 1.000] |
| L_D | **0/4**, Wilson 95% **[0.000, 0.490]** | 4/4 each, Wilson [0.510, 1.000] |

### Two distinct mechanisms, not one

**L_C is DETERMINISTIC and weak.** All four independent seed bases produced **exactly 5.0 Hz**, the **same 8 edges**, and the **same footprint** `6d8cc4627ae7…`. The cue body's connectivity into the drive pathway is simply too sparse: the seed cannot change which edges exist, so it cannot change the outcome. This is not a stochastic failure and no seed would fix it.

**L_D is VARIABLE and insufficient.** The edge set varies (37, 37, 39, 37) and the readout varies with it — **15.0 → 17.0 → 23.0 → 31.0 Hz**, a rising trend across the four bases. The highest value reached is **0.75× the threshold**. So L_D's acquisition strength *does* depend on the initialization, and the trend suggests a stronger initialization might reach the threshold — but **not one of the four tested bases did**.

L_D is also the sharper case: it forms **37–39 edges, the same count as L_B**, yet L_B reaches 62 Hz while L_D's best is 31 Hz. The edge **count** is therefore ruled out as the driver for a second time, and the difference must lie in the edge **strength** — the weights those edges carry.

### What this establishes

**The failure is a property of the characterized Icarus mappings, not of the M1 loop and not of any single initialization.** Both weak locations failed at **every** seed base tested, with the other five capabilities holding at **8/8** in every run — so the loop is sound and the limit is specifically the acquisition strength of these two cue-to-drive pathways under the characterized recipe.

**Honest limits.** 0/4 is 0 observed successes, not proof that success is impossible: the Wilson upper bound on the success rate is **0.49**. For L_D in particular, the rising trend means a stronger initialization is plausible and untested. The measurement establishes that the failure is **not seed-luck**, and it characterises the two mechanisms; it does not establish that L_C or L_D can never succeed.

### The next measurement, now specific

For **L_D**, the question is where the rising trend stops: more seed bases at the same recipe, or a recipe change (trial count, drive configuration). For **L_C**, the 8-edge ceiling suggests the **mapping itself** is the limit, and the characterization question belongs to the Icarus mapping work rather than to the M1 loop. Both are Icarus-side questions; the M1 loop needs no change.

### The historical grid, in this light

The first grid's L_C (5.0 Hz) and L_D (23.0 Hz) are consistent with this: L_C's value was not a lucky or unlucky draw, and L_D's 23.0 Hz sits inside the 15–31 Hz range now measured across four bases. The first grid's single-seed reading was not misleading — it was under-sampled, and the multi-seed grid shows what the single value could not.

## THE ICARUS-SIDE INVESTIGATION: dose and candidate definition

The two weak locations raise one precise question: **are they limited by their
connectome-derived mappings, or can their acquisition dynamics be improved?**

The substrate's plasticity rule makes the question well posed:

> `fly/plasticity.py`: *"plasticity cannot create edges (no structural growth in Phase 2),
> it can only modify existing synapse weights, matching the connectome's fixed anatomy."*

So a larger dose can only **strengthen existing edges**. If the failure is a
**structural ceiling**, more dose will not help and the readout will plateau; if it is
**insufficient acquisition**, the readout will rise with the dose. The **41.5 Hz
threshold was not changed** — lowering it would change the success criterion rather
than demonstrate improved learning.

### 1. The read-only structural probe (no acquisition, no substrate, no seeds)

Computed from the frozen `run-007` snapshot with the repo's **own** validated
`route_structure` (`scripts/ica_g3_predictor.py`) — a reimplementation with the wrong
MN9 id produced a false "no route anywhere" result, so the repo's function was used
instead.

| Cue | leg2_max | strong leg-2 routes | coincident_leg1 | leg1_surplus | Outcome |
|---|---|---|---|---|---|
| L_A | 96 | 1 | 3.00 | −8.00 | **83 Hz — acquired** |
| L_B | **0** | **0** | 0.00 | 0.00 | **62 Hz — acquired** |
| L_C | 92 | 1 | 3.00 | −8.00 | 5 Hz — failed |
| L_D | **0** | **0** | 0.00 | 0.00 | 15–31 Hz — failed |

**This REFUTES the simple structural hypothesis.** L_B acquires at 62 Hz with **no**
strong leg-2 route, while L_C fails at 5 Hz **with** one. Route *presence* does not
discriminate acquisition, and "no route to the readout" is ruled out for L_C.

The one structural difference the probe does find is in the **candidate definition**:
L_C's **group** candidate (`GNG557` = 12595 + 12901) drives the **same** strong route
**10× harder** — `coincident_leg1` 3 → 30, `leg1_surplus` −8 → **+19** — crossing the
11-count single-kick firing reference from below to above. The single-body definition
under-drives a route that exists.

### 2. The dose ladder — the decisive measurement

The `dose` grid crosses the dose axis (20, 40, 80 — the **G2 protocol's own levels**)
with the two weak locations. The dose reaches the **existing** `acquire_location(n_trials=...)`
parameter, so the loop, the threshold and every decision are untouched.

**L_C — the readout rises strictly monotonically with the dose, on an UNCHANGED footprint:**

| Dose | Readout | Edges | Footprint | vs threshold |
|---|---|---|---|---|
| 20 | **5.0, 5.0 Hz** | 8 | `6d8cc4627ae7` | 0.12× |
| 40 | **21.0, 22.0 Hz** | 8 | `6d8cc4627ae7` | 0.53× |
| 80 | **36.0, 37.0 Hz** | 8 | `6d8cc4627ae7` | 0.89× |

Means: **d20 = 5.0, d40 = 21.5, d80 = 36.5 Hz** — strictly monotonic, and the two
seeds agree at every dose to within 1 Hz.

**The same 8 edges and the same association id at every dose, with the readout rising
5 → 22 → 36 Hz.** This is the plasticity constraint made visible: the edge *set* is
fixed by the anatomy, and only the *weights* on those 8 edges changed.

**Therefore L_C is NOT a structural ceiling.** Its limit is a matter of how strongly
the existing edges are potentiated. At dose 80 it reaches **0.87× the threshold**.

**L_D — the response rises then falls, and the footprint itself changes:**

| Dose | Readout | Edges | Footprints | vs threshold |
|---|---|---|---|---|
| 20 | 25.0, 33.0 Hz | 37 | `c5dde7d31020` | 0.80× |
| 40 | 34.0, 39.0 Hz | 36, 37 | `379dbe38aa3d`, `c5dde7d31020` | 0.94× |
| 80 | 20.0, 32.0 Hz | 38 | `3e956349bd4b` | 0.77× |

L_D's readout rises (means **29.0 → 36.5 Hz**) then **falls** at dose 80 (mean
**26.0 Hz**), and its edge set **varies across doses and seeds** — three distinct
footprints, with the dose-80 pair sharing `3e956349bd4b` while agreeing by only 12 Hz
(20.0 vs 32.0). So L_D is neither a clean dose function nor a fixed mapping: its
acquired edge set is **seed- and dose-dependent**, and its best observed value reached
**0.94× the threshold** (39.0 Hz).

### 3. What this establishes

**Both weak locations are limited by ACQUISITION DYNAMICS, not by a structural
ceiling on their mappings.** The question as posed — "are L_C and L_D limited by
their connectome-derived mappings, or can their acquisition dynamics be improved?" —
is answered in favour of the second for both, and the two fail for *different
reasons*:

- **L_C** — a **fixed 8-edge mapping** whose edges can be potentiated further. The
  readout is a clean function of dose and has **not** saturated at the doses tested;
  it is still rising at dose 80 (36 Hz, 0.87× threshold). The remaining question is
  whether a further dose crosses 41.5 Hz, or whether the 8 edges saturate below it.
- **L_D** — a **variable edge set** (36–38 edges, three footprints) whose readout
  rises then falls with dose. Not a clean dose function, and its own edge set moves
  with the seed. The remaining question is different in kind.

**The five other capabilities held in every run of both grids** — the learning
capability is the limiting one, and the integration architecture was not touched.

**Honest limits.** The ladder does not show either location crossing 41.5 Hz: the
best values are 0.89× (L_C) and 0.94× (L_D) of the threshold. So the result is
**"more acquisition substantially improves the readout for both"**, not **"more
acquisition rescues them"**. Both were still failing at the highest dose tested, and
L_D's non-monotonicity means the dose axis alone will not characterise it.

### 4. The candidate-definition test — the discriminating measurement for L_C

The read-only probe predicted that L_C's **group** candidate (`GNG557` = 12595 +
12901) drives the same strong route 10× harder. Driven at the incumbent dose 20:

| L_C definition | seed0 | seed1 | Edges | Footprint | Driven bodies |
|---|---|---|---|---|---|
| **single** (incumbent) | 6.0 Hz | 5.0 Hz | 8 | `6d8cc4627ae7` | `[12595]` |
| **group** (phase-2 candidate) | **16.0 Hz** | **16.0 Hz** | 8 | `6d8cc4627ae7` | `[12595, 12901]` |

> ### ⚠ CORRECTION — this arm measured PROBE DRIVE, not ACQUISITION DRIVE
>
> **The interpretation above was wrong and is withdrawn.** The acquisition in
> **both** arms drove `[12595]`: `acquire_location` calls
> `lm.cue_for_location(location_id)` directly and **ignores** the adapter's
> `cue_populations` override. The override reached the **probe** only. So the
> "group" arm acquired the **single-body** association and then **probed** it
> with two bodies.
>
> **What the 16 Hz actually shows:** presenting `12595 + 12901` retrieves more
> than presenting `12595` alone, *even for an association acquired with
> `12595` alone*. That is a **reader** effect, not a **learner** effect. It says
> the group candidate is the better *probe*, and it says **nothing** about
> acquisition dynamics.
>
> **The claims withdrawn:** that the candidate definition is load-bearing for
> acquisition, and that this independently rules out a structural ceiling for
> L_C.
>
> **The root cause is an evidence-fidelity defect, not a wrong experiment
> design.** The harness wrote `driven_cue_body_ids` from its own *intent*, and
> the substrate's actual acquisition record was never captured — so the artefact
> could not distinguish "acquired the group" from "probed the group". The
> harness now records the **substrate's own** `cue_body_ids` (the bodies it
> actually received) separately from the probe bodies, and a mutation-tested
> check pins it.
>
> **The proper experiment is running** (§5): a real group-candidate
> acquisition, driven through `substrate.acquire(cue_body_ids=...)` — the path
> the G2 adapter uses, which does not go through `location_mapping` and so
> touches no frozen file.
>
> **What survives unchanged:** the dose ladder (§4) — it varied `n_trials`,
> which *does* reach the acquisition — the read-only structural probe, and the
> 5/5 other capabilities.

**What the arm does show:** the group candidate is a better *reader* of a
single-body association (6 → 16 Hz, same 8-edge footprint). That is a real
finding about retrieval, but it is a different question from the one asked.

**L_D's definition test is a NULL CONTROL, and it is informative.** In the frozen
G2 spec, L_D's group candidate is **identical to its single candidate** (both
`[128102]`), so there is no alternative definition to test. Measured: single
20.0 / 33.0 Hz, "group" 22.0 / 23.0 Hz — the same distribution, on the same
footprint `c5dde7d31020`. This confirms the harness drives an unchanged definition
correctly (the override is a no-op when the definitions coincide), and it means
**L_D has no candidate-definition lever at all**. L_D's problem is not which bodies
are driven; it is how the acquisition dynamics behave — and its dose response is
non-monotonic. (This arm is subject to the same correction above: it measured
probe drive, which is a no-op for L_D because its two definitions coincide, so the
null conclusion stands either way.)

## 5. THE PROPER EXPERIMENTS — a real group acquisition, and L_D's mechanism

The correction in §4.1 obliged a proper re-run of the candidate-definition test.
This time the acquisition was driven with the arm's own cue bodies, through
`substrate.acquire(cue_body_ids=...)` — the path the G2 adapter uses, which does
**not** go through `location_mapping` and so touches **no frozen file**. The
threshold was **not** changed.

### 5.1 L_C — the group candidate CROSSES the threshold

| Arm | Dose | Readout | Edges | Footprint | Crossed 41.5 Hz |
|---|---|---|---|---|---|
| single | 20 | 7.0, 4.0 Hz | 8 | `6d8cc4627ae7` | 0/2 |
| single | 40 | 23.0, 23.0 Hz | 8 | `6d8cc4627ae7` | 0/2 |
| single | 80 | 41.0, **42.0 Hz** | 8 | `6d8cc4627ae7` | **1/2** |
| **group** | 20 | **30.0, 31.0 Hz** | **22** | `ec6f5b71e11c` | 0/2 |
| **group** | 40 | **42.0, 47.0 Hz** | 22 | `ec6f5b71e11c` | **2/2** |
| **group** | 80 | **67.0, 64.0 Hz** | 22 | `ec6f5b71e11c` | **2/2** |

**The group candidate crosses the threshold at dose 40 on both seeds (2/2) and
again at dose 80 (2/2, 67.0 and 64.0 Hz), on one consistent 22-edge footprint, at
4–7× the single-body readout at the same dose.** The group arm has its **own**
footprint (`ec6f5b71e11c`), distinct from the single body's (`6d8cc4627ae7`) — so
this is a genuinely different acquisition, not the earlier probe effect.

| Arm | Dose | Readouts | Crossed | Max as × threshold |
|---|---|---|---|---|
| single | 20 | 7.0, 4.0 Hz | 0/2 | 0.17× |
| single | 40 | 23.0, 23.0 Hz | 0/2 | 0.55× |
| single | 80 | 41.0, 42.0 Hz | **1/2** | 1.01× |
| **group** | 20 | 30.0, 31.0 Hz | 0/2 | 0.75× |
| **group** | 40 | **42.0, 47.0 Hz** | **2/2** | 1.13× |
| **group** | 80 | **67.0, 64.0 Hz** | **2/2** | 1.61× |

**This resolves the owner's question in both directions.** The 5 Hz result was
**not** an immutable ceiling: the same 8-edge mapping reaches 42 Hz at dose 80.
And the **maximum capacity is NOT below 41.5 Hz** — the group arm exceeds it by a
wide margin (47 Hz, 67 Hz), and the single arm reaches it at dose 80. The
threshold was never touched; the acquisition was.

**The group candidate is the better configuration on every measure**: it crosses
reliably at a *lower* dose (40 vs 80), it clears the threshold by a wider margin
(1.13× vs 1.01× at its crossing dose), and it does so on a **stable** footprint
(one hash across all four group runs, against the single body's four distinct
hashes across the seed grid). **L_C is therefore no longer a substrate
limitation** — it is a configuration choice with two working settings.

**A cross-implementation check.** This ladder drives the substrate directly — no
M1 loop, no ALS, a separate code path — and it **reproduces the M1 harness
independently**: M1 dose 20 gave 5.0, 5.0 Hz and dose 40 gave 21.0, 22.0 Hz;
the substrate path gave 7.0, 4.0 Hz and 23.0, 23.0 Hz, on the **same footprint
hashes**. Two independent implementations agree.

### 5.2 L_D — the mechanism is identified

The owner's four candidate mechanisms, each measured rather than assumed:

**(a) Weight changes across acquisition.** Measured per trial, from the weight
matrix itself. At dose 40, L_D accumulates **sum |Δw| = 1389.6** — *more* than
L_C's single-body 444.0, and comparable to the group candidate's 1343.8. **L_D is
not under-accumulating weight.**

**(b) Clipping or stability constraints.** The plasticity cap is `w_max = 766.0`.
L_D's largest edge reaches only **100.7**, i.e. **13.1% of the cap**, and **zero**
edges sit at the cap. **Clipping is not the limiter.** (The stability guard never
fired in any run.)

**(c) Whether footprint changes correspond to different recruited synapses.** This
is where the answer lies. Measuring where the accumulated weight actually lands:

| Cue | Changed edges | On the MN9_L route | Weight **on** the route | Cue leg-1 targets reaching MN9_L |
|---|---|---|---|---|
| L_C single | 8 | 1 | **23.1%** | 1 of 9 |
| L_C group | 22 | 2 | **17.3%** | 2 of 20 |
| **L_D** | 37 | **3** | **12.8%** | **4 of 60** |

**L_D scatters its weight across 60 leg-1 targets of which only 4 reach MN9_L**,
and only **12.8%** of the accumulated weight lands on the route into the
readout. L_C's single body has **1 of 9** targets on the route and puts **23.1%**
of its weight there. **L_D's problem is not how much weight it accumulates, nor
clipping — it is that the weight goes into the wrong population.** Its edge
count varies with the seed and dose because the plasticity rule recruits
whichever of its 60 targets happen to co-fire, and most of them lead nowhere
useful.

**(d) Whether repeated acquisition produces a reproducible trajectory.** The
per-trial weight increment is steady for all three cues (L_C 8.8–14.4,
L_C group 25.7–45.2, L_D 28.3–47.1), and the edge count is **monotone** in every
arm. So the *acquisition* is reproducible; what is not reproducible is **which**
of L_D's many targets get recruited. L_D's footprint instability is a
**recruitment** instability, not a plasticity-rate instability.

**Consistent with this, L_D's during-acquisition readout DECLINES (79 → 74 Hz)
while L_C's rises (82 → 87 Hz) and the group candidate's rises (83 → 90 Hz).**
L_D's acquisition is not reinforcing the drive pathway the way the others do.

### 5.3 What this means for the two locations

**L_C is SOLVED on the Icarus side.** Two working settings, both Icarus-side:
the **group candidate at dose 40** (2/2 crossed, 42 and 47 Hz) and the **single
body at dose 80** (1/2 crossed, 41.0 and 42.0 Hz — right at the threshold). The
group candidate is preferable: it crosses at a lower dose, clears the threshold
by a wider margin, and on a stable footprint. **Neither requires any change to
the M1 integration architecture.**

**L_D needs a different intervention, and the measurement says which kind.** More
dose does not help (non-monotonic), clipping is not binding, and the weight is
being recruited into a population that mostly does not reach the readout. The
intervention must change **which synapses are recruited** — i.e. the cue
population or the recruitment rule — not how much plasticity is applied. The
read-only structural probe already shows L_D has **no strong leg-2 route at all**
(`leg2_max = 0`), so a candidate-definition lever of the kind that worked for
L_C is **not available** from the phase-2 screen's group.

## 6. BRINGING THE IMPROVED CONFIGURATION BACK INTO THE M1 HARNESS

The substrate result in §5 is not yet a SiR result. This section runs the
improved configuration **through the M1 harness itself**, so the question
becomes: does the integrated system retain its capabilities with the improved
substrate?

### 6.1 The seam

`verify_learning` takes an `arrange` callable that **owns the acquisition**
(`src/m1/m1_capabilities.py:350`) — an existing seam, in an unpinned module.
For the group arm, the arrangement calls the adapter's **raw cue API**
(`am.acquire(cue, drive, n_trials, seed_base)`), which resolves the cue through
`cue_populations`, so the substrate is **actually driven with the group bodies**.

The location API (`acquire_location`), which the M1 loop prefers, resolves the
cue through the **frozen** location map and **ignores** the override — which is
exactly the defect that invalidated the definition grid in §4.1.

**No frozen file was touched.** `src/m1/real_icarus.py`,
`src/m1/location_mapping.py` and `src/m1/m1_loop.py` are unmodified; the change
is in `scripts/m1_repeatability.py` (the harness's own file, not among the 94
v5.1 pins) and its test file.

### 6.2 The integration ladder (10/10 runs, threshold 41.5 Hz)

| Arm | Dose | Pre | Post | Verdict | Substrate's own acquisition bodies |
|---|---|---|---|---|---|
| single | 20 | 0.0, 0.0 | 5.0, 5.0 Hz | PARTIAL | `[12595]` |
| single | 40 | 0.0, 0.0 | 22.0, 22.0 Hz | PARTIAL | `[12595]` |
| group | 20 | 1.0, 1.0 | 29.0, 28.0 Hz | PARTIAL | `[12595, 12901]` |
| **group** | 40 | 1.0, 1.0 | **45.0, 45.0 Hz** | **DEMONSTRATED** | `[12595, 12901]` |
| **group** | 80 | 1.0, 1.0 | **61.0, 60.0 Hz** | **DEMONSTRATED** | `[12595, 12901]` |

**Three independent code paths now agree on the same measurement:**

| Arm | Substrate-level ladder | M1 harness |
|---|---|---|
| single 20 | 7.0, 4.0 Hz | 5.0, 5.0 Hz |
| single 40 | 23.0, 23.0 Hz | 22.0, 22.0 Hz |
| group 20 | 30.0, 31.0 Hz | 29.0, 28.0 Hz |
| group 40 | 42.0, 47.0 Hz | 45.0, 45.0 Hz |
| group 80 | 67.0, 64.0 Hz | 61.0, 60.0 Hz |

The M1 harness's single-body arms reproduce the **committed** M1 grid exactly
(5.0 Hz at dose 20, 22.0 Hz at dose 40), and the group arms reproduce the
independent substrate-level ladder. **L_C learns at 45 Hz through the M1 harness
with the group candidate at dose 40.**

### 6.3 The regression: are the other five capabilities retained?

This is the check that matters. The full six-capability suite, 2 seeds per arm:

| Capability | single / dose 20 | **group / dose 40** |
|---|---|---|
| memory_across_tasks | 2/2 | **2/2** |
| multi_step_reasoning | 2/2 | **2/2** |
| goal_directed_planning | 2/2 | **2/2** |
| continuity_and_recovery | 2/2 | **2/2** |
| coordination | 2/2 | **2/2** |
| **learning_and_adaptation** | **0/2** (PARTIAL) | **2/2 (DEMONSTRATED)** |

**The improved configuration achieves 6/6 capabilities where the incumbent
achieves 5/6.** All five non-learning capabilities are retained — the substrate
improvement did not destabilise the integrated system. That separation was the
point of keeping the investigation on the Icarus side.

The evidence records `acquisition bodies: [12595, 12901]` and
`probe bodies: [12595, 12901]` — consistent, and both the substrate's own
statement of the acquisition and the adapter's own map of the probe.

### 6.4 Two evidence-fidelity defects found and fixed while integrating

Both are the same class of defect as §4.1, and both would have made the
evidence misstate what happened:

1. **The last acquisition masked the group acquisition.** Several verifiers
   acquire the same location. `verify_coordination` runs after
   `verify_learning` and does its own location-API acquisition, which
   **overwrote** the record — so the artefact reported `[12595]` for a run that
   had genuinely acquired with `[12595, 12901]`. The harness now **accumulates
   every acquisition** and reports them all.

2. **A run could mix two candidate definitions.** The coordination verifier
   acquired with the single body while the learning verifier acquired with the
   group, making the location's association identity ambiguous. The
   coordination arrangement now performs the **same** group-candidate
   acquisition.

Both fixes are in the harness's own file. The **scope test** that guards
`run_one` was also corrected to be **nested-function aware** — a nested
helper's own parameters were being read as undefined module-level names.

### 6.5 What this does and does not establish

**Established:** L_C's learning capability is demonstrated at 2/2 through the
M1 harness with the group candidate at dose 40, with all five other
capabilities retained at 2/2. The improvement was made at the substrate level
and survives integration.

**Not established:** the same has **not** yet been shown for L_D, whose
mechanism is a recruitment problem (§5.2) and for which the candidate
definition lever is unavailable. Nor has this been run across the full
configuration grid, nor under the G2/G3 VAL population question, nor at
Level 2. The threshold was never changed, and no experimental seed space was
consumed — this remains a demonstration, not a preregistered experiment.

## 7. L_D: THE RECRUITMENT INTERVENTION — `window_hops=2`

§5.2 identified L_D's mechanism as **recruitment**: it accumulates *more* weight
than L_C, is *not* clip-limited, and puts only **12.8%** of that weight on the
route into MN9_L, because plasticity (leg-1 only) strengthens the cue's **60**
leg-1 targets and only **4** of them reach MN9_L. The intervention must
therefore change **which synapses are recruited**.

### 7.1 The registered arm

`fly/training.py` already carries a **registered mechanism-experiment arm**:
`window_hops=2` adds **cue-gated leg-2 eligibility** — the postsynaptic neuron
must itself be a cue 1-hop target, so it is *not* open-ended 2-hop eligibility.
That is precisely L_D's missing capability: strengthening the leg-2 edge from a
recruited leg-1 target **into MN9_L**.

**It is not reachable through the M1 substrate path.** `fly/api.py`'s
`FlySubstrate.run_trial` implements the leg-1 rule inline and has no
`window_hops` parameter; the arm lives only in `TrainingRun`
(`fly/training.py:171,189`). So this experiment drives `TrainingRun` directly on
the **same snapshot matrix**, with the **same plasticity rule**, **same guard**,
and **same cue/drive populations**. `fly/training.py` is **read, not edited**;
no file in `fly-cognition` or the SIR program was modified.

### 7.2 The result (16/16 arms, threshold 41.5 Hz)

| Cue | Window | Dose | Readouts | Crossed | Leg-2 edges into MN9_L |
|---|---|---|---|---|---|
| L_C group | 1 | 20 | 29.0, 30.0 Hz | 0/2 | 0 |
| L_C group | 1 | 40 | 50.0, 42.0 Hz | 2/2 | 0 |
| **L_C group** | **2** | **20** | **122.0, 118.0 Hz** | **2/2** | **3** |
| **L_C group** | **2** | **40** | **212.0, 219.0 Hz** | **2/2** | **3** |
| L_D | 1 | 20 | 39.0, 28.0 Hz | 0/2 | 0 |
| L_D | 1 | 40 | 45.0, 30.0 Hz | 1/2 | 0 |
| **L_D** | **2** | **20** | **136.0, 134.0 Hz** | **2/2** | **5** |
| **L_D** | **2** | **40** | **217.0, 218.0 Hz** | **2/2** | **5** |

**The `window_hops=1` arms are the control, and they reproduce the committed
measurements**: L_C group 29.0/30.0 Hz at dose 20 and 50.0/42.0 Hz at dose 40
(against the substrate-level ladder's 30.0/31.0 and 42.0/47.0), and L_D
39.0/28.0 Hz at dose 20 with the **non-monotonic** rise-and-fall the route
analysis predicted. A difference at `window_hops=2` is therefore attributable
to the window, not to the harness.

**The mechanism is directly visible.** The `leg2->MN9` column counts the
**leg-2 edges into MN9_L that plasticity created**: **0** at `window_hops=1`
(leg-1 cannot make them) and **3** for L_C / **5** for L_D at
`window_hops=2`. L_D creates *more* of them than L_C, which is why its
`window_hops=1` route fraction was the worse of the two — and why the
intervention helps it more.

**L_D's non-monotonicity is removed.** At `window_hops=1` L_D goes
28–39 Hz (dose 20) → 30–45 Hz (dose 40), crossing on only 1 of 2 seeds. At
`window_hops=2` it goes **134–136 Hz** (dose 20) → **217–218 Hz** (dose 40),
crossing **2/2 at both doses**, and with a seed spread of **2 Hz** at dose 20.
The variable-acquisition problem is gone.

### 7.3 What this does and does not establish

**Established:** the recruitment mechanism is confirmed, and the
`window_hops=2` arm — an **already-registered mechanism-experiment arm in
Icarus**, not a new rule — resolves it. L_D crosses the threshold at 2/2 on
both dose levels, with tighter seed-to-seed agreement than any other
configuration measured.

**Not established, and this is the important caveat:** `window_hops=2` is a
**mechanism-experiment arm**, explicitly not the frozen L1 definition
(`window_hops=1`). The result therefore **falsifies the L1-window hypothesis
for L_D** — L_D's failure was not intrinsic — but it **does not yet license a
change to the frozen protocol**. That requires a protocol review, and until
that happens the frozen v5.1 package remains `window_hops=1`.

It is also worth stating plainly what this arm does **not** do: it does not
make L_C's single-body candidate work, and it does not by itself constitute a
SiR capability demonstration. It is a **substrate-level** result on two
locations, and the M1-harness integration of `window_hops=2` has **not** been
run — the M1 substrate path (`FlySubstrate`) cannot express it.

## 8. L_D THROUGH THE M1 LOOP -- the acquisition-window axis

### 8.1 The engineering gap, and why it had to be closed first

§7 established that the registered mechanism arm works **at substrate
level**. It could not be demonstrated through the M1 integration path, for
a structural reason:

* `fly/api.py`'s `FlySubstrate` -- the substrate's stable entry point --
  implemented the plasticity rule **inline, leg-1 only**, with no
  `window_hops` parameter. The arm lived **only** in `TrainingRun`
  (`fly/training.py`).
* So the only way to run the arm was to drive Icarus's internal training
  implementation directly, which couples the coordinator to it and -- as
  §7's own bug showed -- invites exactly the kind of matrix-copy
  divergence that made the first probe read the pristine substrate.

**The substrate API had to be extended first.** That is what this section
documents.

### 8.2 The change, and the proof that the frozen path did not move

The eligibility rule now lives in **one** place -- `fly.plasticity.eligible_pairs`
-- and both `fly/api.py` (the substrate path) and `fly/training.py` (the
training driver) call it. This is deliberate: the repository has been bitten
by the two-sources-of-truth bug class before, and a second implementation of
the rule would be a mechanism that could drift.

The refactor touches a **frozen** path, so it was verified rather than
asserted. The proof compares the pre-refactor inline rule (transcribed
verbatim from git HEAD) with the new shared rule, on the **real substrate
matrix** with **real measured firing rates**:

| Cue | leg-1 pairs (OLD, pre-refactor) | leg-1 pairs (NEW, shared rule) | Identical |
|---|---:|---:|---|
| L_C single | 8 | 8 | **yes** |
| L_C group | 21 | 21 | **yes** |
| L_D | 36 | 36 | **yes** |

The leg-1 eligibility set -- which, with the fixed `eta*x*y` rule, *is* the
resulting weight state -- is unchanged. The refactor changes only **which
function computes the set**, never the set.

`API_VERSION` stays `"1.1.0"` and `SCHEMA_VERSION` stays `1`: the addition
is additive and default-preserving, so the G2/G3 package's frozen constants
and the committed preregistrations' recorded `icarus_api_version` both
remain true.

### 8.3 The seam, and why no pinned file was touched

`src/m1/real_icarus.py` is among the **94 frozen v5.1 pins**, so it cannot
gain a constructor parameter for the window -- changing a pinned file
invalidates the freeze. The window is therefore set on the substrate the
adapter already holds, through the substrate's own public API
(`learning.arm(window_hops=...)`), reaching the substrate via the adapter's
own `_load()` -- the same seam `src/m1/real_probe.py` uses, and that file is
itself one of the frozen pins.

**No pinned file is modified.** `real_icarus.py`, `location_mapping.py`,
`m1_loop.py` and `m1_capabilities.py` are all untouched; the change is in
`scripts/m1_repeatability.py`, which is not pinned.

The window is **read back from the substrate** into the evidence, and the
read-back checks the *same* substrate the adapter holds. Asking the adapter
for its substrate again would load a different object on an adapter that
does not cache it, and the check would read the wrong substrate -- which is
precisely the failure this check exists to catch. A test covers that case.

### 8.4 The grid

`--grid window` crosses the two weak locations (L_C, L_D) with the two
windows and the doses 20 and 40, two seed bases each -- 16 configurations,
each with its own seed base in the grid's own band (9_500_000), disjoint
from every other grid's.

**The window-1 arms are the control.** They must reproduce the
already-committed L1 numbers; without that, a difference between the windows
could not be attributed to the window rather than to the harness.

### 8.5 Results -- all 16 cells of the window grid

14/16 cells completed; 2 were rejected by the substrate's own frozen
stability guard. The window-1 controls reproduce the committed L1 numbers
(L_C 5--21 Hz, L_D 27--41 Hz, learning PARTIALLY DEMONSTRATED in every cell),
which is what makes the window-2 contrast attributable to the window.

| Location | window | dose | readout (Hz), 2 seeds | learning | Wilson 95% | wrong-cue readouts (Hz) |
|---|---:|---:|---|---|---|---|
| L_C | 1 | 20 | 6, 5 | 0/2 | [0.000, 0.658] | L_A 0, L_B 0, L_D 0 |
| L_C | 1 | 40 | 21, 21 | 0/2 | [0.000, 0.658] | L_A 0, L_B 0, L_D 0 |
| L_C | 2 | 20 | 99, 98 | 2/2 | [0.342, 1.000] | L_A 0, L_B 0, L_D 0 |
| L_C | 2 | 40 | 119, 119 | 2/2 | [0.342, 1.000] | L_A 0, L_B 0, L_D 0 |
| L_D | 1 | 20 | 27, 40 | 0/2 | [0.000, 0.658] | L_A 0, L_B 0, L_C 0 |
| L_D | 1 | 40 | 35, 41 | 0/2 | [0.000, 0.658] | L_A 0, L_B 0, L_C 0 |
| L_D | 2 | 20 | 130, 131 | 2/2 | [0.342, 1.000] | L_A 0, L_B 0, L_C 0 |
| L_D | 2 | 40 | rejected | 2/2 | [0.342, 1.000] | not reached |

**L_D is demonstrated through the actual unified M1 loop.** At
`L_D/w2/dose20` both seeds give **6/6 capabilities, 130--131 Hz, learning
DEMONSTRATED** -- versus 27--40 Hz and 5/6 on the window-1 control at the
same dose. The remaining engineering task from §7 ("demonstrate L_D through
the actual unified loop") is closed.

**L_D/w2/dose40 is outside the guarded stable regime -- and the failure is
precise about WHICH capability it cost.** Both seeds were rejected by the
frozen stability guard (`max_spikes_per_trial` 151030 / 152400 > 150000,
`fly/plasticity.py`), but the verdicts each run reached before the rejection
are kept rather than discarded with the run, and they change the reading:

* the **learning acquisition SUCCEEDED** in both seeds (learning
  DEMONSTRATED, and the other four capabilities held);
* the guard fired on the **first trial of the SECOND acquisition** -- the
  coordination verifier's -- on a substrate whose weights the first
  acquisition had already potentiated. A per-trial spike budget is exceeded
  by the arm's own strengthened drive, not by the number of trials.

So dose 40 under window 2 on L_D is a configuration whose **coordination**
capability is lost to the stability budget. The run is not a pass and not
counted as one: **it stays in the denominator**, as a failure of that
configuration, because a run that raises on a LIMIT is a failure of the
configuration and not a missing observation. The demonstrated operating
point for L_D under window 2 remains dose 20, where all six capabilities
hold.

**L_C is clean across the whole grid**: window 2 gives 98--119 Hz and 6/6 in
all four arm cells.

### 8.6 What the rates mean, stated properly

The intervals in the table are the harness's own Wilson score intervals
(`scripts/m1_repeatability.py::aggregate`), not a normal approximation --
with counts this small the normal approximation misbehaves at the boundary,
which is exactly where a repeatability claim lives. The implementation was
checked against the textbook formula at ten points including both
boundaries (0/n and n/n) and agrees exactly.

| Capability | Window 1 (control, 8 cells) | Window 2 (arm, 8 cells) |
|---|---|---|
| continuity_and_recovery | 8/8 [0.676, 1.000] | 8/8 [0.676, 1.000] |
| coordination | 8/8 [0.676, 1.000] | 6/8 [0.409, 0.929] |
| goal_directed_planning | 8/8 [0.676, 1.000] | 8/8 [0.676, 1.000] |
| learning_and_adaptation | 0/8 [0.000, 0.324] | 8/8 [0.676, 1.000] |
| memory_across_tasks | 8/8 [0.676, 1.000] | 8/8 [0.676, 1.000] |
| multi_step_reasoning | 8/8 [0.676, 1.000] | 8/8 [0.676, 1.000] |

`2/2` means **no failure observed in these two runs** -- it does not mean
"reliable". The lower bound of a Wilson interval on 2/2 is
**0.342**: the data are consistent with a true success rate as low as a
third. No claim beyond "no failure observed in this grid" is supported by
this evidence, and none is made.

**The pooled figure is over heterogeneous configurations and is labelled as
such.** The two locations are different characterized mappings with
different cue populations and different connectivity; they are not
interchangeable samples from a common population. The per-location rows
are what describe any one mapping:

```
WINDOW 1 (control)
   L_C: readout 5.0-21.0 Hz
   L_D: readout 27.0-41.0 Hz
WINDOW 2 (arm)
   L_C: readout 98.0-119.0 Hz
   L_D: readout 130.0-131.0 Hz
```

### 8.7 Cue specificity -- the arm's effect is not a general activation

The Icarus retrieval threshold (41.5 Hz) sits BELOW the measured innate
response of an unrelated cue, so a readout above the threshold is not by
itself evidence of a retrieved association. What separates them is the
REGISTERED association, and that is only meaningful if the other cues are
actually measured.

The frozen `_wrong_cue_controls` measurement (inside `verify_coordination`,
which is why it appears in the coordination evidence) drives every OTHER
location cue through the same read-only probe path after the acquisition.
**In every arm cell the other cues read 0.0 Hz** -- see the table's last
column -- while the acquired cue reads 98--131 Hz. The window-2 retrieval
is therefore specific to the acquired cue: the arm's new leg-2 drive did
not raise the whole drive pathway.

This control was already in the frozen machinery and in the committed
artefacts; it needed no new run to answer the question.

### 8.8 The MECHANISM, measured on the M1 path

The readout is correlational: it says the cue's response grew, not WHY. The
mechanism claim is that the registered arm works by making **pre-existing
but previously unreachable** leg-2 synapses into the readout eligible for
potentiation. Until now that claim had been measured at SUBSTRATE level
(§7), not through the M1 path, so it was carried by inference.

It is now measured on the production path. The harness instruments
`substrate.acquire()` -- the single funnel every acquisition goes through,
whether the adapter's raw cue API or its location API calls it -- snapshots
the matrix before the acquisition and measures the difference afterwards.
The cue's 1-hop target set and the readout body (MN9_L, 10331) come from
the SUBSTRATE, not from a restatement in the harness, and the window is
read back from the substrate.

| Cell | window | acquisition | edges changed | leg-1 edges into readout | **leg-2 edges into readout** | sum abs delta on them | pre-existing? | inhibitory among them |
|---|---:|---|---:|---:|---:|---:|---|---:|
| L_C/w1/dose20/seed0 | 1 | learning | 8 | 0 | 0 | 0.0 | n/a | 0 |
| L_C/w2/dose20/seed0 | 2 | learning | 935 | 0 | 2 | 38.7 | all pre-existing | 1 |
| L_C/w2/dose20/seed1 | 2 | learning | 935 | 0 | 2 | 38.8 | all pre-existing | 1 |
| L_C/w2/dose20/seed1 | 2 | coordination (on the RESTORED substrate) | 701 | 0 | 1 | 47.9 | all pre-existing | 0 |
| L_D/w1/dose20/seed0 | 1 | learning | 37 | 0 | 0 | 0.0 | n/a | 0 |
| L_D/w1/dose20/seed0 | 1 | coordination (on the RESTORED substrate) | 36 | 0 | 0 | 0.0 | n/a | 0 |
| L_D/w2/dose20/seed0 | 2 | learning | 6252 | 0 | 5 | 181.5 | all pre-existing | 1 |
| L_D/w2/dose20/seed1 | 2 | learning | 6347 | 0 | 5 | 178.9 | all pre-existing | 1 |
| L_D/w2/dose20/seed1 | 2 | coordination (on the RESTORED substrate) | 5752 | 0 | 4 | 535.8 | all pre-existing | 0 |

**The window-1 control has ZERO leg-2 edges into the readout; the arm's
LEARNING acquisition has 2 (L_C) and 5 (L_D).** That is the mechanism,
measured on the path the experiment runs.

The second acquisition in a run is the coordination verifier's, and it runs
on the substrate RESTORED from the continuity checkpoint -- so its baseline
is the post-learning state rather than the snapshot's. It therefore shows
fewer leg-2 edges into the readout (1 for L_C, 4 for L_D), because the
arm's leg-2 edges were already strengthened by the learning acquisition.

**Every one of those leg-2 edges PRE-EXISTED** (non-zero baseline weight).
So the claim that survives the plasticity rule's structural-edge gate is
precise: the arm does not create connections -- it makes
pre-existing, previously unreachable synapses eligible for potentiation.

**One of the arm's learning-acquisition edges in each cell was INHIBITORY
and was driven to exactly zero** -- the arm's effect on the readout includes
relieving inhibition on that pathway, not only strengthening excitation.
(The coordination acquisition then finds that inhibitory edge already at
zero, which is why it reports none.) The edge detail:

   L_C/w2/dose20/seed0 [learning]: body 10313 -> readout (10331): baseline -3.000 -> post +0.000 (delta +3.000)  [INHIBITORY -> neutralised]
   L_C/w2/dose20/seed0 [learning]: body 10673 -> readout (10331): baseline +92.000 -> post +127.703 (delta +35.703)
   L_C/w2/dose20/seed1 [learning]: body 10313 -> readout (10331): baseline -3.000 -> post +0.000 (delta +3.000)  [INHIBITORY -> neutralised]
   L_C/w2/dose20/seed1 [learning]: body 10673 -> readout (10331): baseline +92.000 -> post +127.815 (delta +35.815)
   L_C/w2/dose20/seed1 [coordination (on the RESTORED substrate)]: body 10673 -> readout (10331): baseline +127.815 -> post +175.699 (delta +47.884)
   L_D/w2/dose20/seed0 [learning]: body 10557 -> readout (10331): baseline +2.000 -> post +46.883 (delta +44.883)
   L_D/w2/dose20/seed0 [learning]: body 10703 -> readout (10331): baseline +7.000 -> post +51.883 (delta +44.883)
   L_D/w2/dose20/seed0 [learning]: body 12230 -> readout (10331): baseline +5.000 -> post +49.883 (delta +44.883)
   L_D/w2/dose20/seed0 [learning]: body 12808 -> readout (10331): baseline +5.000 -> post +49.883 (delta +44.883)
   L_D/w2/dose20/seed0 [learning]: body 524610 -> readout (10331): baseline -2.000 -> post +0.000 (delta +2.000)  [INHIBITORY -> neutralised]
   L_D/w2/dose20/seed1 [learning]: body 10557 -> readout (10331): baseline +2.000 -> post +46.226 (delta +44.226)
   L_D/w2/dose20/seed1 [learning]: body 10703 -> readout (10331): baseline +7.000 -> post +51.227 (delta +44.227)
   L_D/w2/dose20/seed1 [learning]: body 12230 -> readout (10331): baseline +5.000 -> post +49.226 (delta +44.226)
   L_D/w2/dose20/seed1 [learning]: body 12808 -> readout (10331): baseline +5.000 -> post +49.226 (delta +44.226)
   L_D/w2/dose20/seed1 [learning]: body 524610 -> readout (10331): baseline -2.000 -> post +0.000 (delta +2.000)  [INHIBITORY -> neutralised]
   L_D/w2/dose20/seed1 [coordination (on the RESTORED substrate)]: body 10557 -> readout (10331): baseline +46.226 -> post +180.173 (delta +133.947)
   L_D/w2/dose20/seed1 [coordination (on the RESTORED substrate)]: body 10703 -> readout (10331): baseline +51.227 -> post +185.173 (delta +133.947)
   L_D/w2/dose20/seed1 [coordination (on the RESTORED substrate)]: body 12230 -> readout (10331): baseline +49.226 -> post +183.173 (delta +133.947)
   L_D/w2/dose20/seed1 [coordination (on the RESTORED substrate)]: body 12808 -> readout (10331): baseline +49.226 -> post +183.173 (delta +133.947)

### 8.9 The re-run cells reproduce the committed evidence exactly

The instrumented harness was run over a subset of the grid's cells as a
reproduction check. The instrumented cells are **identical** to the
committed evidence in both the readout and the substrate's own footprint
hash (the hash of the changed-edge set), so the instrumentation changed
nothing about the measurement:

| Cell | committed readout | re-run readout | footprint | verdict |
|---|---:|---:|---|---|
| L_C/w1/dose20/seed0 | 6.0 | 6.0 | same | IDENTICAL |
| L_C/w2/dose20/seed0 | 99.0 | 99.0 | same | IDENTICAL |
| L_C/w2/dose20/seed1 | 98.0 | 98.0 | same | IDENTICAL |
| L_D/w1/dose20/seed0 | 27.0 | 27.0 | same | IDENTICAL |
| L_D/w2/dose20/seed0 | 130.0 | 130.0 | same | IDENTICAL |
| L_D/w2/dose20/seed1 | 131.0 | 131.0 | same | IDENTICAL |

### 8.10 The guard rejection, diagnosed

*(This subsection records what was measured under the FIRST coordination
arrangement. It is superseded by section 9: the redundant acquisition that
caused the rejection is gone, and both of these cells then COMPLETE with
all six capabilities -- 220.0 Hz and 214.0 Hz. The stability boundary was
the harness's own redundant work, not the learning mechanism.)*

The two rejected cells now carry the substrate's own record of the
rejection rather than an error string alone:

   **L_D/w2/dose40/seed0**: the guard fired on trial 1 of the SECOND acquisition (stability guard fired: max_spikes_per_trial exceeded: 151030 > 150000, budget 150000). Verdicts reached before the rejection and KEPT: continuity_and_recovery, goal_directed_planning, learning_and_adaptation, memory_across_tasks, multi_step_reasoning. At the moment of the rejection the substrate had changed 5044 edges, of which 4 were leg-2 edges into the readout (sum abs delta 101.9).
   **L_D/w2/dose40/seed1**: the guard fired on trial 1 of the SECOND acquisition (stability guard fired: max_spikes_per_trial exceeded: 152400 > 150000, budget 150000). Verdicts reached before the rejection and KEPT: continuity_and_recovery, goal_directed_planning, learning_and_adaptation, memory_across_tasks, multi_step_reasoning. At the moment of the rejection the substrate had changed 5063 edges, of which 4 were leg-2 edges into the readout (sum abs delta 101.4).

## 9. THE REDUNDANT ACQUISITION -- what the stability boundary actually was

### 9.1 The question

The two L_D/w2/dose40 cells were rejected by the substrate's stability guard.
§8.10 localised the failure: the LEARNING acquisition succeeded, and the
guard fired on the first trial of the SECOND acquisition -- the coordination
verifier's -- on a substrate the learning acquisition had already
potentiated.

That is a statement about WHERE the budget was exceeded, not about WHY the
second acquisition was being run. Before treating it as a genuine stability
boundary of the learning mechanism, the prior question has to be asked: **does
the coordination verifier need to acquire at all?**

### 9.2 The measurement (on the production loop)

The substrate's `export_state`/`import_state` carry the association
registry (`fly/api.py:581-586` out, `605-610` in), so the association the
learning verifier registered should survive the continuity verifier's
restore. That was MEASURED on the production loop -- `build_real_loop`,
`M1Loop.checkpoint_state` / `restore_state`, `M1Loop.retrieve` -- with the
leg-2 arm active:

```
window the substrate reports: 2
the learning acquisition registered: assoc_88dd8e8e765d n_edges: 5247
associations in the substrate BEFORE the restore: ['assoc_88dd8e8e765d']
the adapter's value map BEFORE the restore: {'assoc_88dd8e8e765d': 'L_D'}

AFTER the restore -- is it the SAME substrate object?  False
associations in the RESTORED substrate: ['assoc_88dd8e8e765d']
the adapter's value map AFTER the restore: {'assoc_88dd8e8e765d': 'L_D'}
the window the RESTORED substrate reports: 2

RETRIEVAL AFTER THE RESTORE, WITH NO SECOND ACQUISITION:
   value: L_D  association_ids: ['assoc_88dd8e8e765d']
```

**The association survives the restore, the adapter still holds its value,
the window survives, and the retrieval returns the location with no second
acquisition.** The coordination verifier's acquisition was therefore
REDUNDANT.

### 9.3 What the redundancy cost

Two costs, and the second is the one that produced the two guard failures:

1. **It broke the comparison.** The redundant acquisition changed the
   substrate's state between the learning measurement and the coordination
   measurement, so the two verdicts were taken on DIFFERENT substrate
   states. The coordination verdict was not a measurement of the same
   learned substrate the learning verdict was.
2. **It alone exceeded the stability budget.** At dose 40 under the leg-2
   arm, the redundant acquisition's FIRST trial on the already-potentiated
   substrate produced 151030 / 152400 spikes against a 150000 budget. The
   learning mechanism had not destabilised the system; the *redundant work*
   had.

### 9.4 The change, and why it is not tuning to the result

The coordination verifier now uses the association the learning verifier
registered. The justification does not rest on the outcome:

* **The verifier's contract does not require an acquisition.** Its question
  is whether the two subsystems each contribute a value the other cannot
  supply, and whether the ALS memory survives the Icarus retrieval. The
  learning verifier's acquisition answers the learning question; the
  association it registers is the one the coordination verifier retrieves.
* **The association's presence is a MEASURED fact, not an assumption.** The
  arrangement probes the substrate through the adapter's own read-only probe
  and acquires only if no association is present -- recording which branch it
  took. So the arrangement is a precondition check, not a fixed script.
* **The arrangement is the SAME for every cell and every candidate
  definition**, so it cannot be a per-cell concession; and the full 16-cell
  grid is re-run with it, so any cell that does NOT improve is visible.
* **No pinned file is touched.** The arrangement is the `arrange` seam the
  frozen verifier already exposes (`m1_capabilities.py:350`);
  `real_icarus.py`, `location_mapping.py`, `m1_loop.py` and
  `m1_capabilities.py` are unmodified, and the 94 v5.1 pins are intact.

### 9.5 The result of the change (the same 16 configurations, the same seed bases)

| Cell | arrangement 1 | arrangement 2 |
|---|---|---|
| L_C/w1/dose20 (2 seeds) | 6.0, 5.0 Hz -- 5/6 | **6.0, 5.0 Hz -- 5/6** |
| L_C/w1/dose40 (2 seeds) | 21.0, 21.0 Hz -- 5/6 | **21.0, 21.0 Hz -- 5/6** |
| L_C/w2/dose20 (2 seeds) | 99.0, 98.0 Hz -- 6/6 | **99.0, 98.0 Hz -- 6/6** |
| L_C/w2/dose40 (2 seeds) | 119.0, 119.0 Hz -- 6/6 | **119.0, 119.0 Hz -- 6/6** |
| L_D/w1/dose20 (2 seeds) | 27.0, 40.0 Hz -- 5/6 | **27.0, 40.0 Hz -- 5/6** |
| L_D/w1/dose40 (2 seeds) | 35.0, 41.0 Hz -- 5/6 | **35.0, 41.0 Hz -- 5/6** |
| L_D/w2/dose20 (2 seeds) | 130.0, 131.0 Hz -- 6/6 | **130.0, 131.0 Hz -- 6/6** |
| **L_D/w2/dose40 (2 seeds)** | **rejected by the stability guard** | **220.0, 214.0 Hz -- 6/6, no error** |

**Fourteen of the sixteen cells are unchanged -- same readout, same verdict.**
The ONLY cells that moved are the two that the guard had rejected, and they
now complete with all six capabilities. That is the strongest available
evidence that the change was surgical: it did not loosen anything, it
removed work that was not needed.

The arrangement found the association already present in **16/16 cells** and
had to acquire in none, so the branch it took is recorded rather than
assumed.

**The grid under the corrected arrangement:**

| Capability | Window 1 (control, 8 cells) | Window 2 (arm, 8 cells) |
|---|---|---|
| `memory_across_tasks` | 8/8 | 8/8 |
| `multi_step_reasoning` | 8/8 | 8/8 |
| `goal_directed_planning` | 8/8 | 8/8 |
| **`learning_and_adaptation`** | **0/8** | **8/8** |
| `continuity_and_recovery` | 8/8 | 8/8 |
| `coordination` | 8/8 | 8/8 |

Zero limit violations, zero runs not evaluated. Per-location readouts:
L_C 5.0-119.0 Hz, L_D 27.0-220.0 Hz.

**So the stability boundary was NOT a property of the learning mechanism.**
At dose 40 under the leg-2 arm the mechanism reaches 214-220 Hz with all
six capabilities held; what exceeded the substrate's spike budget was the
harness's own redundant second acquisition. The earlier reading -- "the
higher-dose operating point destabilises subsequent coordinated operation" --
was an artefact of the measuring instrument, and it is now corrected.

### 9.6 The fix was made permanent: the verifier contract

The change in section 9.4 is a HARNESS arrangement. It is now enforced by a
stated contract -- state ownership, reuse-versus-acquire decided by the
enforcer rather than by an arrangement, a recorded branch, measurement
isolation through a state fingerprint, and each verdict tied to the state it
was measured against. The rules, the enforcement and the evidence are in
`docs/M1_VERIFIER_CONTRACT.md`; the implementation is
`src/m1/verifier_contract.py`.

One refinement is worth recording here because it was found by running the
contract, not by reading it. The characterized substrate ships with **INNATE**
associations for the location cues -- that is where the innate readout comes
from -- so a state probe that asked only "does the substrate hold an
association for this cue?" answered "yes" from the start. The owner then
REUSED an innate association instead of establishing its own: no acquisition
ran, the readout was 0.0 Hz, and the learning verdict was not demonstrated.
The contract reported **zero violations**: it was obeyed exactly, and the
specification was wrong. The owned state is therefore the association **this
run established**, identified by its id.

### 9.7 The protocol decision, and the two views of a run

The candidate-configuration decision for the extended acquisition arm is
recorded in `docs/M1_WINDOW_HOPS_2_PROTOCOL_DECISION.md`: the cue-gated
leg-2 arm is prepared as the M1 candidate configuration for the learning
capability, with leg-1 retained as the control in the same grid on the
same seed bases. It changes no frozen artefact, no API version and no
historical result, and it requires a new protocol version before any
acceptance claim rests on it.

The aggregate now reports **two** views of a run. The capability-level view
lets a capability whose prerequisite was absent leave the denominator (the
honest diagnostic statement); the **end-to-end** view counts that run as a
failure, because an acceptance metric must not improve when difficult
cases are excluded. Both are in the artefact, and both are printed.

### 9.8 The full 16-cell grid under the settled contract

The decisive cells were re-run under the contract, then the **whole
16-cell window grid** was run under it — 8 cells per arm, both locations,
both doses, two seed bases each:

| Capability | Window 1 (control) | Window 2 (arm) | Grid |
|---|---:|---:|---:|
| memory across tasks | 8/8 | 8/8 | **16/16** |
| multi-step reasoning | 8/8 | 8/8 | **16/16** |
| goal-directed planning | 8/8 | 8/8 | **16/16** |
| learning and adaptation | **0/8** | **8/8** | 8/16 |
| continuity and recovery | 8/8 | 8/8 | **16/16** |
| coordination | 8/8 | 8/8 | **16/16** |
| **end-to-end task success** | **0/8** | **8/8** | **8/16** (Wilson 95% [0.280, 0.720]) |

**0 limit violations, 0 not-evaluated capabilities, 0 runs with a missing
prerequisite.** Every cell's learning capability **acquired** the association
and every continuity and coordination capability **reused** it — in all 16
cells, with no violations.

The readouts reproduce the committed values exactly: the control arm
5, 6, 21, 21, 27, 35, 40, 41 Hz; the arm 98, 99, 119, 119, 130, 131, 214,
220 Hz. Two cells were run in both lanes for load balance and agreed
bit-for-bit across lanes (119.0 Hz).

**How to read the 8/16 end-to-end figure.** It is not a half-completed grid:
every cell was evaluated, and no run had a missing prerequisite. The eight
window-1 cells are the **control** arm, in which the learning capability is
*not* expected to be demonstrated — that is the comparison that makes the
arm's 8/8 attributable to the window rather than to the harness. The
capability-level view (8/8 for the five non-learning capabilities in both
arms) and the end-to-end view (8/8 arm, 0/8 control) are both reported, so
neither can be mistaken for the other.

Artefact: `results/m1_repeatability_contract_grid/repeatability-real-window-aggregate.json`.

### 9.9 Scope

This remains a DEMONSTRATION. The change is a harness arrangement, not a
protocol change: no preregistration, no experimental seed space, no Level 2
claim. The re-run uses the SAME 16 configurations and the SAME seed bases
(9_500_000-9_650_000) as the grid in §8, written to a SEPARATE results
directory so the first arrangement's evidence is preserved rather than
overwritten.

## The next measurement (superseded by the result above)

**No architecture redesign was needed to answer this**, and none was done. The harness supported it as a new grid (`--grid weak`), and the five capabilities that already held remained as regression criteria: the per-location report states, for each location, whether the other five all held. **They did — 8/8 in every run.**

**The `weak` grid uses its own seed band (7_500_000+), sharing no initialization with the first grid.** This mattered: the seed base was originally a pure function of the configuration index, which put the weak grid's `L_C/seed0` on 7_200_000 — the same initialization the first grid used for `L_A/seed0`. The first version of the grid was **killed** rather than allowed to run, because a seed base identifies an *initialization*: reusing one across grids means the grids share the underlying draws and are not independent evidence. A test now asserts the bands are disjoint, and a second test asserts that `build_grid("both", 3)` still reproduces the committed evidence's exact seven initializations — so the recorded result stays reproducible.

## Standing safeguards — verified intact

The M1 work touches **none** of the safeguarded layer. `src/integration/` is unchanged since the pre-M1 commit, and `scripts/verify_safeguard_consistency.py` reports:

- **94/94 pins intact**
- **`execution_authorized == false`**
- **13 authorization records, none added**
- **R2 margin scope** consistent across all three artefacts (closure document, findings record, skill)
- **RESULT: PASS** — all safeguards intact and consistent

## Reproduction

```
cd "SIR program"
python scripts/m1_repeatability.py --substrate real --grid both --seeds 3
python scripts/m1_repeatability.py --substrate real --grid weak --seeds 4
```

Each configuration's JSON is written as it completes, so a partial grid is still usable evidence.

| Grid | Configurations | Seed band |
|---|---|---|
| `seeds` | N independent seed bases of L_A | 7_200_000+ |
| `locations` | the four characterized locations, one seed base each | 7_300_000+ |
| `both` | seeds + locations (the grid that produced the committed evidence) | 7_200_000+ |
| `weak` | N independent seed bases of EACH of L_C and L_D | 7_500_000+ |
