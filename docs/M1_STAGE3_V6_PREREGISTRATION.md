# M1 Stage 3 — V6 preregistration

**Protocol:** M1-STAGE3-V6, version 6.0.0
**Title:** Content specificity of the ALS read-back under state manipulation
**Created:** 2026-11-20
**Status:** preregistered content, **NOT authorized to execute**

The machine-readable form is `results/m1_stage3_v6/preregistration.json`.
It is tracked in git (force-added past the `results/*` ignore rule, as the
`m1_stage3/execution` artefacts are), and its content hash is recorded here
so that this tracked document binds it:

```
sha256(results/m1_stage3_v6/preregistration.json) = 83f8d0c1be2154604051075841d51cc97c986422ddb3d4e5a49c64cb5d06b98e
```

The freeze manifest for this package does not exist yet; when it is
written it will pin this file by the same hash.

---

## 1. The question

> **When the ALS read-back is consulted after a state manipulation, does it
> report the content that is in the ALS, or the content that was in the
> world?**

This is the question v5.1's A4 arm was meant to test and never did: in
that run the donor manipulation was recorded as `requested: shuffled,
applied: none`, so the "shuffled" arm shared the intact arm's state hash
and the specificity control was a copy of the condition it controlled.

The owner's decision (D5, F1) is that this is V6's **primary** claim. The
task-level question is secondary; the integrated six-capability loop is
already demonstrated by the M1 grid.

## 2. The hypotheses

| | Hypothesis | Falsified by |
|---|---|---|
| **H1** | in the `intact` arm the read-back returns the **encoded** cell | the intact arm returns a different cell |
| **H2** | in the `shuffled` arm the read-back returns the **installed donor's** cell | the shuffled arm returns the original cell, or a third cell |
| **H3** | in the `blanked` arm the read-back returns **no content** | the blanked arm returns a cell |
| **H4** | in the `no-als` arm there is **no ALS and no read-back consulted**, so the answer — the location's canonical cell, which is the **world's** — cannot depend on the ALS's content | the no-ALS arm's answer tracks the manipulated content |
| **H0** | the read-back's answer is independent of the ALS's content | — |

## 3. The arms and their control roles

| Arm | Manipulation | Expected read-back | Control role |
|---|---|---|---|
| `intact` | none | the encoded cell | the reference condition |
| `shuffled` | a constructed, verified donor | the donor's cell | **content specificity** — the only difference from `intact` is *which* content |
| `blanked` | the substrate's blank state | no content | **content presence** — the difference from `intact` is *whether* there is content |
| `no-als` | no ALS | the world answer | **the world answer** — what the agent does with no memory to consult |

The control properties are **enforced**, not assumed: **I2** (the
requested manipulation was the one applied), **I3** (a manipulated arm's
state differs from the intact arm's — the F10 lesson, now mechanical), and
the donor's construction and verification (a donor that cannot be built
raises, and the arm is refused).

## 4. The design — and the finding that shaped it

**n = 8 per arm, 32 units, four arms at each of eight cells.**

**The replicate unit is the codebook cell, not the seed.** This was
measured, not assumed. The ALS's trained configuration builds its base
graph with a fixed seed (`numpy.random.default_rng(0)` in
`src/m1/v51_als.py:_cue_env`) and its cue environment with `seed=0`, so
the read-back is a **deterministic function of (cell, delay, budget)**.
Three different harness seed bases produced **identical state
fingerprints and identical decoded cells** in both the intact and the
shuffled arm. Eight seed-replicates of one cell would therefore have been
eight copies of one computation, and the binomial test would have counted
one observation eight times.

So the eight replicates are **eight distinct cells**, and the claim is a
**generalisation claim across the codebook** — a stronger and more honest
claim than repeating one deterministic case, and one the binomial test can
legitimately treat as draws against the chance rate.

**The replicate assignment is fixed here, before any run:**

| Replicate | Encoded cell | Donor cell | Note |
|---|---|---|---|
| 0 | `[3,4]` | `[3,5]` | L_A's canonical cell |
| 1 | `[4,4]` | `[4,5]` | L_B's canonical cell |
| 2 | `[3,5]` | `[3,4]` | L_C's canonical cell |
| 3 | `[1,5]` | `[1,4]` | L_D's canonical cell |
| 4 | `[5,4]` | `[5,5]` | |
| 5 | `[6,4]` | `[6,5]` | |
| 6 | `[1,4]` | `[1,5]` | |
| 7 | `[2,5]` | `[2,4]` | |

The rule is "the donor is the codebook cell at index (encoded index + 7)
mod 14". Every donor differs from its encoded cell, and the eight donors
are eight distinct cells. The assignment was checked against the real
substrate before it was fixed: **all 8 donors decoded to their own cell**
at the frozen horizon.

**The seed's role.** The seed varies the Icarus/environment side — the
secondary task-level endpoint — and is recorded for provenance. It does
**not** vary the ALS's trajectory. The band starts at **10,500,000** with
a step of 10,000 per replicate, disjoint from the Icarus protocol base
(≤ 3,300,000), the G2/G3 VAL space (≤ 5,487,999) and the M1 harness's
whole band space (**7,000,000–10,000,000**: its grid bands start at
7,200,000, 7,300,000, 7,500,000, 7,600,000, 9,000,000 and 9,500,000, each
with a span of *n_configs* × 10,000).

**This was corrected during the freeze step, before anything was frozen,
allocated or run.** The draft band was **9,000,000** — which is the M1
`definition` grid's band start — and the draft exclusions treated band
*starts* as band *ends*. A band start is not a band end; the exclusion is
now the M1 harness's band space as a range.

## 5. The plan

One plan, read by both the gate and the executor:

| Parameter | Value | Why |
|---|---|---|
| acquisition budget | **6** | the largest the substrate permits; a budget that truncates the phase is the F11 failure mode |
| read-back delay | **6** | the frozen horizon the decoder was fitted at; the decode is out of distribution away from it |
| interrupt point | **6** | defined, so the gate and the executor read the same plan |
| decode threshold | **0.0** | the G3 selection's own threshold, unchanged |
| `window_hops` | **2** | the configuration in which the M1 grid demonstrated learning (8/8). **This is V6's own preregistered parameter; it is not a countersignature of D2.** It is the acquisition-plasticity window of the substrate that *acquires* (the Icarus side), set on that substrate and read back from it; the **primary** endpoint — the ALS read-back's content — does not depend on it, and the secondary task-level endpoint does |
| arm order | randomised within the band, and recorded | so substrate drift cannot align with an arm |

## 6. The endpoints

**Primary — `content_follows_installed`:** the read-back's decoded cell
equals the cell the arm installed (the encoded cell for `intact`, the
donor's cell for `shuffled`, and **no cell** for `blanked`). It is
derived from the recorded decoded cell, never from a status flag. Its
**chance rate is 1/14** — the decoder names one of the frozen codebook's
14 cells — which is what makes n = 8 sufficient.

**Secondary (descriptive only, with intervals reported, not corrected for
multiplicity):** the v5.1 composite `md_complete`, carried forward
verbatim with its "derived from the recorded endpoints block only" rule;
`readback_used`; `with_minus_without`; `state_continuity`.

**Success** is exact cell equality. The decode's acceptance is the G3
selection's own threshold. The acquisition's sufficiency is the
substrate's own `has_encoded_cue`, observed.

**A unit failing any of I1–I12 is INVALID: excluded from the claim AND
counted as a failure.**

## 7. The decision rule

The exact one-sided binomial against the chance rate 1/14, the Wilson
95% interval always reported, and a three-way rule fixed in advance:

| Observed | exact one-sided *p* | Wilson 95% | the rule says |
|---|---|---|---|
| 8/8 | 6.8 × 10⁻¹⁰ | [0.676, 1.000] | **demonstrated** |
| 7/8 | 7.1 × 10⁻⁸ | [0.529, 0.978] | **demonstrated** |
| 6/8 | 3.3 × 10⁻⁶ | [0.409, 0.929] | **demonstrated** |
| 5/8 | 8.7 × 10⁻⁵ | [0.306, 0.863] | **inconclusive** |
| 4/8 | 1.4 × 10⁻³ | [0.215, 0.785] | **inconclusive** |
| 3/8 | 1.6 × 10⁻² | [0.137, 0.694] | **inconclusive** |
| 2/8 | 1.1 × 10⁻¹ | [0.071, 0.591] | **not demonstrated** |
| ≤ 1/8 | ≥ 0.45 | — | **not demonstrated** |

* **demonstrated** — at least **6 of 8** correct **and** the exact
  one-sided *p* < 0.01;
* **not demonstrated** — at most **2 of 8** correct (under the null,
  P(X ≤ 2) = 0.984, so this is consistent with chance);
* **inconclusive** — 3, 4 or 5 of 8, with the count, the interval and the
  *p*-value all reported.

**Why the count threshold rather than the *p*-value alone.** A *p*-value
at 3/8 is already 0.0155, which would call a marginal result
"significant", and the *p*-value is sensitive to the chance rate's exact
value (1/14 versus 1/13 moves it materially at low counts) while the
count is not. The **6-of-8** threshold is the v5.1 protocol's own
convention, carried forward rather than invented. Both conditions are
required for "demonstrated", so neither can be satisfied by an artefact
of the other.

**The Wilson interval is reported in every branch, and its lower bound is
compared with the chance rate (1/14 ≈ 0.071), not with zero.**

## 7a. The analysis is part of the package

**The mechanism that produces the verdict is in the package, not beside
it.** `src/m1/v6_analysis.py` applies this preregistration's decision rule
to the recorded units; it is pinned by the freeze and its rules are
mutation-proven (22/22 mutants killed, each against a passing control).

The analysis reads its rule from THIS preregistration — nothing about the
thresholds, the chance rate, the arm the decision is taken on, the control
arm, the decision's view, or the branch-to-conclusion mapping is hardcoded
in the code. Four fields make that possible, and they are frozen here:

| field | value | what it fixes |
|---|---|---|
| `decision_rule.primary_arm` | **shuffled** | the content-following question: does the read-back return the **installed donor's** cell? The positive conclusion already names this arm and the intact arm as its control; the field makes the choice mechanical rather than inferred |
| `decision_rule.control_arm` | **intact** | the control: the read-back must return the **encoded** cell there. Its count is the *m/8* the conclusion's wording reports |
| `decision_rule.decision_view` | **end_to_end** | the view whose denominator is the protocol's **population**, so a missing or invalidated unit lowers the rate instead of vanishing from it. The capability-level view is reported alongside, and any disagreement between the two is reported |
| `decision_rule.branches` | demonstrated→positive, not_demonstrated→negative, inconclusive→inconclusive | which conclusion each branch of the rule selects, so the wording is looked up in §8 rather than written by hand |

**The two views are never interchanged.** The capability-level view's
denominator excludes invalid units and units in which the criterion was
never exercised; the end-to-end view's is the population. Both are
reported with their own counts, intervals and p-values.

**The invalid-unit rule is enforced in code.** A unit that failed any check
counts as a **failure**, is listed with the checks that failed it, and
leaves the capability-level denominator.

**One canonical name.** The expected class is `expected_class` — the same
name in the producer, in the consumer and in the tests. A record without
it, or with an empty one, is refused rather than guessed at; and a verdict
without a recorded derivation is refused, because an endpoint may not be
derived from a status flag.

**The confusion matrix is scored over the executed set**, with the
population denominator reported beside it.

**The analysis refuses inputs that do not match the protocol:** a
different arm family, a seed manifest that disagrees with the design,
units pooled from different plans, a missing chance rate, a missing
primary arm, a missing branch mapping, or a count that falls outside
every branch of the frozen rule.

## 8. The permitted conclusions

Fixed before the run, in the same register as the v5.1 narrowing.

**If demonstrated:**

> *May be said:* "Under the V6 configuration, the ALS read-back returned
> the installed donor's cell in *k*/8 distinct codebook cells, while the
> intact arm returned the encoded cell in *m*/8. The read-back therefore
> tracked the ALS's content rather than the world."
>
> *May not be said:* that the memory generalises beyond the trained
> checkpoint and the frozen 14-cell codebook; that the content drives task
> performance beyond the endpoints measured; that the memory is necessary
> for the task; anything about Level 2.

**If not demonstrated:**

> *May be said:* "Under the V6 configuration the read-back did not track
> the installed content (*k*/8 against a 1/14 chance rate)."
>
> *Must be said with it:* that this is consistent with an effect smaller
> than the design can resolve — with n = 8, an effect in fewer than 6 of 8
> replicates will not reach significance.
>
> *May not be said:* that the ALS does not carry content — the blanked and
> no-ALS arms distinguish "no content" from "the wrong content".

**If inconclusive:**

> *May be said:* "The V6 run did not resolve whether the read-back tracks
> the installed content (*k*/8, Wilson [*lo*, *hi*], exact one-sided *p*)."
>
> *Must be said with it:* the count, the interval and the *p*-value; and
> where the *p*-value is already below 0.05, that the result is
> *suggestive but below the protocol's own 6-of-8 convention*.
>
> *May not be said:* anything in the directional language of the two
> branches above.

**True in every branch:** the checks I1–I12 ran on every unit, and their
outcomes are reported with the results, including any unit they
invalidated; the frozen package and this run's artefacts with their
hashes; and that **neither branch establishes Level 2**.

## 9. The constraints (given, not debated)

1. the read-back is valid only at the frozen horizon (6), and the
   executor refuses an acquisition budget above it;
2. the decoder is bound to one trained checkpoint and one 14-cell
   codebook;
3. the ALS's native cue addressing is the only route that reaches the
   resource;
4. the ALS's trajectory is deterministic given (cell, delay, budget): the
   replicate unit is the codebook cell;
5. the seed band is disjoint from the Icarus protocol base, the G2/G3 VAL
   space and the M1 demonstration band;
6. the checks I1–I12 run on every unit, and an invalidated unit is
   excluded from the claim **and** counted as a failure;
7. the plan is read from this preregistration, and the gate and the
   executor must read the same one;
8. the execution requires an authorization record; the CLI refuses to run
   without one;
9. **nothing here countersigns D2, changes the M1 harness or changes the
   substrate's default.**

## 10. The known limitations

* the ALS's read-back is deterministic given (cell, delay, budget): the
  eight replicates are eight distinct codebook cells, not eight
  independent initialisations, and the claim is a generalisation claim
  across the codebook;
* the eight cells were **deliberately selected** — the four characterized
  locations first, then four more codebook cells — so the claim is
  **bounded to those cells and to the tested codebook regime**, not
  unrestricted generalisation to arbitrary cues or substrates;
* n = 8 supports evidence about the mechanism, not guaranteed power for
  every plausible effect size; an effect in fewer than 6 of 8 replicates
  will not reach significance, so a null result remains consistent with a
  small effect;
* the decoder is fitted to one checkpoint and one cue protocol: the
  result does not generalise beyond them;
* the secondary endpoints are descriptive only and are not corrected for
  multiplicity;
* **V6 does not establish Level 2.**

## 11. What has not happened

* **No execution.** The CLI refuses to run without an authorization
  record.
* **No freeze.** The freeze manifest for this package does not exist yet;
  the preregistration is pinned by hash when it is written.
* **No authorization.** The gate suite must pass, and an independent
  read-only review must inspect the frozen package, before the execution
  authorization is considered.
* **No seed consumed.** The band is declared, not allocated.
* **D2 is untouched.** V6's `window_hops=2` is V6's own preregistered
  parameter; the M1 candidate configuration remains the owner's unsigned
  decision.
