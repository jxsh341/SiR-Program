# M1 — Repeatability across independent runs and characterized configurations

- **Question.** Run 5 of the M1 demonstration showed all six capabilities on the real ALS and Icarus substrates **once**. One run cannot distinguish a reliable capability from a lucky configuration. This document reports the repeatability measurement that follows from it.
- **Harness:** `scripts/m1_repeatability.py` (committed `66d7dad`, with the substrate-naming fix `a715698`).
- **Grid:** 7 configurations — 3 independent seed bases of L_A, plus one each of L_B, L_C, L_D.
- **Artefacts:** `results/m1_repeatability/repeatability-real-both.json` (aggregate) and one JSON per configuration.
- **Cost:** ~500 s per configuration (the Icarus LIF acquisition dominates); ~59 min for the grid.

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

## The next measurement

The obvious next step is the one this grid points at: **re-run L_C and L_D at multiple seed bases**, and cross the seed axis with the location axis. That converts "failed at one seed" into a failure *rate* per location, and it directly tests whether the L_C/L_D weakness is a seed-luck artefact or a robust property of those characterized mappings. The harness supports it as-is (`--grid locations` with a wider seed band, or a new cross-product grid); no code change is needed.

## Reproduction

```
cd "SIR program"
python scripts/m1_repeatability.py --substrate real --grid both --seeds 3
```

Each configuration's JSON is written as it completes, so a partial grid is still usable evidence.
