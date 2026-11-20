# V6 — scientific decision brief

**What this document is.** The material for the owner's six scientific
decisions. It states each decision as a question, sets out the options,
gives the evidence that bears on each option, and says what each choice
would license and what it would not.

**What it is not.** It is not a protocol, not a preregistration, not a
freeze and not an authorization. It allocates no seed and runs no
experiment. The engineering is ready; this is the specification that must
now determine it.

**The discipline it follows.** The decisions must be made on the science,
not inferred from what the implementation happens to make convenient. So
every recommendation below is grounded in the substrate's *characterised*
behaviour — the measured decoder accuracy, the frozen horizon, the
existing protocol's own stated limitations — and not in "the code already
does this". Where the evidence does not point, this document says so and
leaves the choice open.

---

## 0. The ground truth these decisions rest on

Everything below is measured or frozen; none of it is assumed.

| Fact | Value | Where it comes from |
|---|---|---|
| the ALS decoder's held-out accuracy | **448/448** (location accuracy 1.0) | the G3 selection recorded in `results/m1_stage3_v51/gates.json` |
| the decoder's candidate / configuration | C5 / `CFG-TRAINED` | the same |
| the read-back's valid horizon | **delay 6** — the decode is fitted at that horizon and degrades away from it | `frozen_parameters.readback_delay = 6`; the port's own `read_back_state` |
| the codebook's size | **14 cue cells** | the G3 selection |
| the acquisition's reach | the resource is reached by presenting the cue — the ALS's **native** cue addressing; a flat feature vector measures 0/8 at every horizon | `src/m1/m1_loop.py:231-269` |
| the M1 integrated loop | 5 capabilities **16/16**; learning **8/16** (window-1 control 0/8, window-2 arm 8/8); end-to-end **8/16** | `results/m1_repeatability_contract_grid` |
| the M1 candidate configuration | `window_hops=2` — **unsigned** (D2) | `docs/M1_WINDOW_HOPS_2_PROTOCOL_DECISION.md` |
| what v5.1 established | the observed task-completion outcomes and the ALS-condition differences; **not** content-specificity, **not** acquisition-before-test, **not** anti-circularity | `docs/M1_STAGE3_V51_CLAIM_NARROWING.md` |
| the v5.1 protocol's own stated power limit | with n=8, an effect in fewer than 6 of 8 seeds will not reach significance, so a null result remains consistent with a small effect | the preregistration's `known_limitations` |
| the v6 substrate's real behaviour | the intact arm's read-back returns the encoded cell `[3,4]`; the shuffled arm's returns the installed donor's cell `[2,4]` | the real-substrate demonstration, `docs/M1_STAGE3_V6_IMPLEMENTATION_STATUS.md` |
| **the ALS's trajectory is DETERMINISTIC** | the trained configuration builds its base graph with `numpy.random.default_rng(0)` and its cue environment with `seed=0`: the read-back is a function of (cell, delay, budget). Three different harness seed bases produced **identical** state fingerprints and identical decoded cells | measured 2026-11-20, `src/m1/v51_als.py:_cue_env` |

**The single most important fact in this table is the decoder's 448/448
held-out accuracy.** It means the read-back is a *reliable decoder of the
cell that is in the ALS*. That is what makes V6's primary question
answerable at n=8 with overwhelming power — and it is also exactly why
the question must be about *which content is in the ALS*, because the
decoder itself is not the uncertain part.

---

## 1. Decision 1 — the hypothesis V6 tests

### The question, stated as one sentence

> **When the ALS's read-back is consulted after a state manipulation, does
> it report the content that is in the ALS — or the content that was in
> the world?**

### Why this question and not another

The question has to be one the substrate can answer, and it has to be one
the v5.1 run could not. Three candidates:

| Candidate framing | What it would establish | Assessment |
|---|---|---|
| **(A) Content-specificity of retrieval** — does the read-back report the installed content rather than the world? | that the ALS's content is what drives the read-back | **Recommended as primary.** It is directly measurable, it has high power (chance 1/14), and it is the property v5.1's A4 arm was *supposed* to test but never tested. |
| **(B) Non-circularity of acquisition** — is the memory acquired before the test phase, without the read-back? | that the content existed before it was read | **Necessary but not sufficient.** It is now *observable* (I1), so it can be a **precondition** on every arm rather than a hypothesis: every unit must show an observed acquisition, or it is invalid. |
| **(C) The integrated six-capability loop** — does the memory participate in a task decision end to end? | the M1 demonstration | **Already demonstrated**, under the verifier contract, for `window_hops=2`. Repeating it in V6 would consume seeds without adding evidence; it belongs as a **secondary** endpoint, and only if the owner wants a task-level claim from V6's run. |

### The hypothesis set, with falsifiers

| # | Hypothesis | Falsified by |
|---|---|---|
| H1 | in the intact arm, the read-back returns the **encoded** cell | the intact arm's read-back returns a different cell |
| H2 | in the shuffled arm, the read-back returns the **installed donor's** cell | the shuffled arm's read-back returns the original cell (i.e. the manipulation did not take) or a third cell |
| H3 | in the blanked arm, the read-back returns **no content** | the blanked arm's read-back returns a cell |
| H4 | in the no-ALS arm, the agent's answer comes from the **world** | the no-ALS arm's answer tracks the manipulated content |
| H0 (the null) | the read-back's answer is independent of the ALS's content | — |

**H1–H3 are the content question; H4 is the control that makes them
interpretable.** Without H4, a system that always answered the world's
cell would look identical to one that used its memory on H1 alone.

### A note on the implementation's convenience

The real-substrate demonstration shows H2 holding once, in one unit. That
is a **plumbing demonstration**, not evidence for H2: it was one unit on
one seed with no controls and no statistics. It is listed in the ground
truth because it shows the manipulation is *capable* of being observed —
not because it supports the hypothesis.

---

## 2. Decision 2 — the arms and their controls

### The recommended family

| Arm | The ALS's content | What it controls for | H |
|---|---|---|---|
| `intact` | the encoded cell X | the reference condition | H1 |
| `shuffled` | a constructed donor carrying Y ≠ X | **content-specificity**: the only difference from `intact` is *which content* | H2 |
| `blanked` | nothing (the substrate's blank state) | **content-presence**: the difference from `intact` is *whether there is content* | H3 |
| `no-als` | no ALS at all | **the world answer**: what the agent does with no memory to consult | H4 |

### Why these four, and why not the v5.1 family of seven

The v5.1 family also carried `e2e-md-icarus-only`,
`e2e-md-no-perturbation` and `e2e-md-stateless`. Two reasons to drop
them from a *primary* family:

1. **Each arm costs seeds, and the power problem is already known.** With
   n=8 per arm and a 1/14 chance rate, the content endpoints are
   comfortably powered; the task-completion endpoints were not (the v5.1
   protocol's own limitation). Adding arms that do not bear on H1–H4
   spends the budget where it buys least.
2. **`no-perturbation` and `intact` are the same condition** in the v5.1
   design, and `stateless` and `no-als` overlap. The recommended family
   keeps one arm per distinct control role.

They can be retained as **secondary** arms if the owner wants the
task-level claim (decision 4, below), at the cost of a smaller n per arm.

### The replicate structure

**n = 8 per arm, 32 units: four arms at each of eight distinct cells.**

The replicate is a **cell**, not a seed, because the ALS's read-back is
deterministic given (cell, delay, budget) — the measurement above. The
eight encoded cells are pre-registered: the four characterized locations'
canonical cells first (L_A `[3,4]`, L_B `[4,4]`, L_C `[3,5]`, L_D
`[1,5]`), then four more codebook cells; and each donor is the codebook
cell at index (encoded index + 7) mod 14, so every donor differs from its
encoded cell and the eight donors are eight distinct cells. The
assignment was verified against the real substrate before it was fixed:
all eight donors decoded to their own cell.

### The control properties that are enforced, not assumed

| Property | Enforced by | What it would catch |
|---|---|---|
| a manipulated arm's state differs from the intact arm's | **I3** (set-level; the arm family is compared, not the unit alone) | F10: a "shuffled" arm that is secretly the intact arm |
| the requested manipulation was the one applied | **I2** | F10: `requested: shuffled, applied: none` |
| the donor was constructed and verified | the executor raises `DonorError`; the unit is invalid | a donor that could not be built being quietly skipped |
| the acquisition was observed | **I1** | F11: a declared acquisition that never happened |

**A control that shares the experimental arm's state is not a control.**
That is the single lesson of F10, and it is now a mechanical check rather
than a hope.

---

## 3. Decision 3 — the acquisition and manipulation conditions

### What the substrate permits (not a choice)

| Constraint | Consequence |
|---|---|
| the read-back is valid only at the **frozen horizon (6)** | the acquisition's budget may not exceed 6; the executor **refuses** a larger one, because the decode would then be taken out of distribution |
| the decode is fitted to **one** trained checkpoint and **one** cue protocol (14 cells) | the result does not generalise to another checkpoint or another codebook |
| the ALS's **native** cue addressing is the only route that reaches the resource | a flat feature vector is not a substitute; the encoded cell must come from the codebook |
| the donor must be built by the substrate from a **source seed** in the manifest | a donor assembled by hand is not a donor |

### The choices that remain

| # | Choice | Options | Recommendation |
|---|---|---|---|
| 3a | the acquisition budget (steps in the acquisition phase) | 1, 3, or 6 | **6** — the largest the substrate permits. The F11 lesson was a budget that *truncated* the phase; the maximum removes that failure mode, and it lands exactly on the horizon the decoder was fitted at |
| 3b | the delay at which the read-back is taken | 6 (the frozen horizon) | **6** — the only value at which the decoder is in-distribution |
| 3c | the donor's source seed | a seed from the V6 band, disjoint from every other protocol's | a dedicated, manifest-recorded seed per unit, **disjoint** from the Icarus protocol base (3,300,000), the G2/G3 VAL space (≤ 5,487,999) and the M1 demonstration base (≥ 7,200,000) |
| 3d | the donor's cell | one of the 14 codebook cells ≠ the encoded cell | **fixed per unit by the manifest**, so the donor is reproducible and the contrast is balanced across cells |
| 3e | V6's `window_hops` | 1 (the substrate default) or 2 (the M1 candidate) | **2** — *if and only if* the owner also resolves D2, since window 2 is the configuration in which the M1 grid demonstrated learning (8/8). **If D2 stays unsigned, V6 must preregister 1**, or the run would quietly rely on a decision that has not been made. This is a fork, not a technicality |
| 3f | the arm order and the run order | fixed or randomised | **randomised within the seed band**, and recorded — so that any drift in the substrate over a run cannot align with an arm |

---

## 4. Decision 4 — the outcome measures and thresholds

### The recommended primary endpoint

**`content_follows_installed`** — for each unit, the read-back's decoded
cell equals the cell the arm installed (the encoded cell for `intact`, the
donor's cell for `shuffled`, and *no cell* for `blanked`).

Why this and not the v5.1 composite: it is derived from a recorded
endpoint (the decoded cell) rather than from a status flag; it is exactly
what the manipulation varies; and it has a **1/14 chance rate**, which is
what makes n=8 sufficient.

### The recommended secondary endpoints

| Endpoint | Definition | Note |
|---|---|---|
| `md_complete` | the v5.1 composite, unchanged — six requirements, derived from the recorded endpoints block only | carried forward verbatim so the two protocols are comparable; it is the **task-level** claim |
| `readback_used` | the read-back was consulted and its value entered the action selection | the M1 contract already enforces this as an owned state |
| `with_minus_without` | the difference the read-back makes to the agent's action | the direct measure of "the memory mattered" |
| `state_continuity` | the installed content survived the checkpoint/restore | I5 and the M1 contract's ownership rules |

### The thresholds

| Threshold | Recommendation | Why |
|---|---|---|
| the decode's own acceptance | the G3 selection's own threshold (**0.0**), unchanged | it is the fitted decoder's threshold; a new one would be a new, unfitted instrument |
| the endpoint's success | **exact cell equality** | a distance metric would be an unfitted quantity; equality is the property under test |
| the acquisition's sufficiency | the substrate's own `has_encoded_cue`, observed | the substrate's statement, not ours |
| the excluded-unit rule | a unit failing any of I1–I12 is **INVALID**: excluded from the claim and counted as a **failure** | the M1 lesson: an excluded case must never improve a rate |

---

## 5. Decision 5 — the statistical decision criteria

### The recommended design

| # | Choice | Options | Recommendation |
|---|---|---|---|
| 5a | n per arm | 6, 8, 12, 16 | **8** — the existing protocol's scale, and enough for the content endpoint: 8/8 against the 1/14 chance rate gives an exact one-sided **p = 6.8 × 10⁻¹⁰** |
| 5b | the primary contrast | one pre-registered primary contrast, or a family of three | **one**: `shuffled` vs `intact` — *does the read-back follow the installed content?* The other contrasts (`intact` vs `blanked`, `shuffled` vs `blanked`) are pre-registered **secondary** contrasts, reported but not corrected. This avoids the multiplicity problem rather than correcting for it |
| 5c | the test | an exact binomial against the chance rate; or a Wilson interval alone; or a Bayesian posterior | **the exact binomial** (one-sided, against 1/14) **plus** the Wilson interval **always reported**. The interval is what makes a small n honest; the test is what makes a decision |
| 5d | the decision rule | a two-way rule (demonstrated / not) or a three-way (demonstrated / not demonstrated / inconclusive) | **three-way**, with the thresholds fixed now — see the table below |

### The decision rule, with the numbers it rests on

The content endpoint's chance rate is **1/14** (the decoder picks one of
the 14 codebook cells), so at n = 8 the exact one-sided binomial gives:

| observed | exact one-sided *p* | Wilson 95% | the rule says |
|---|---|---|---|
| 8/8 | 6.8 × 10⁻¹⁰ | [0.676, 1.000] | **demonstrated** |
| 7/8 | 7.1 × 10⁻⁸ | [0.529, 0.978] | **demonstrated** |
| 6/8 | 3.3 × 10⁻⁶ | [0.409, 0.929] | **demonstrated** |
| 5/8 | 8.7 × 10⁻⁵ | [0.306, 0.863] | **inconclusive** |
| 4/8 | 1.4 × 10⁻³ | [0.215, 0.785] | **inconclusive** |
| 3/8 | 1.6 × 10⁻² | [0.137, 0.694] | **inconclusive** |
| 2/8 | 1.1 × 10⁻¹ | [0.071, 0.591] | **not demonstrated** |
| ≤ 1/8 | ≥ 0.45 | — | **not demonstrated** |

**The rule:**

* **demonstrated** — at least **6 of 8** correct **and** the exact
  one-sided *p* < 0.01;
* **not demonstrated** — at most **2 of 8** correct (under the null,
  P(X ≤ 2) = 0.984, so this is consistent with chance);
* **inconclusive** — 3, 4 or 5 of 8.

**Why the count threshold rather than the *p*-value alone.** A *p*-value
at 3/8 is already 0.0155, which would call a marginal result
"significant" — and the *p*-value is sensitive to the chance rate's exact
value (1/14 versus 1/13 moves it materially at low counts), while the
count is not. The **6-of-8** threshold is the v5.1 protocol's own
convention, carried forward rather than invented. The two conditions are
both required for "demonstrated", so neither can be satisfied by an
artefact of the other.

**The Wilson interval is reported in every branch, and its lower bound is
compared with the chance rate (1/14 ≈ 0.071), not with zero.** At 8/8 the
interval is [0.676, 1.000] — its lower bound is far above chance, which is
what "demonstrated" means here. At 3/8 the interval is [0.137, 0.694],
which spans the chance rate: that is what "inconclusive" means here.
| 5e | the secondary endpoints' treatment | corrected, uncorrected, or descriptive only | **descriptive only**, with their intervals reported. They are not the claim |
| 5f | the unit of analysis | the unit, or the seed, or the codebook cell | **the codebook cell** — the ALS's trajectory is deterministic given (cell, delay, budget), so eight seed-replicates of one cell would be one observation counted eight times. The eight replicates are eight **distinct cells**, all four arms are run at each, and the claim is a generalisation claim across the codebook. (This supersedes the draft's seed-pairing, which the measurement invalidated.) |

### What the rule must not do

* It must not let an invalid unit leave the denominator (the M1 two-view
  rule: an end-to-end metric counts a missing prerequisite as a failure).
* It must not report a rate without its interval.
* It must not treat "inconclusive" as "not demonstrated", or as
  "demonstrated" with a caveat.

---

## 6. Decision 6 — the conclusion mapping

This is the decision that makes the run interpretable *after* it happens,
and it must be written **before** the run. The claim vocabulary below is
in the same register as the v5.1 narrowing: what may be said, and what may
not.

### If the primary result is positive (≥ 6/8, p < 0.01)

> **May be said:** "Under the V6 configuration, the ALS read-back returned
> the installed donor's cell in *k*/8 units while the intact arm returned
> the encoded cell in *m*/8. The read-back therefore tracked the ALS's
> content rather than the world."
>
> **May not be said:** that the memory generalises beyond the trained
> checkpoint and codebook; that the content drives task performance
> beyond the endpoints measured; that the memory is necessary for the task
> (that is the secondary endpoint's claim); anything about Level 2.

### If the primary result is negative (≤ 2/8)

> **May be said:** "Under the V6 configuration the read-back did not track
> the installed content (*k*/8 correct against a 1/14 chance rate)."
>
> **Must be said with it:** that this result is consistent with an effect
> smaller than the design can resolve — the v5.1 protocol's own limitation,
> carried forward: with n=8, an effect in fewer than 6 of 8 seeds will not
> reach significance.
>
> **May not be said:** that the ALS does not carry content (the blanked
> and no-ALS arms distinguish "no content" from "the wrong content").

### If inconclusive (3, 4 or 5 of 8)

> **May be said:** "The V6 run did not resolve whether the read-back
> tracks the installed content (*k*/8, Wilson [*lo*, *hi*], exact
> one-sided *p*)."
>
> **Must be said with it:** the count, the interval and the *p*-value — and
> where the *p*-value is already below 0.05 (3/8 gives 0.0155), that the
> result is *suggestive but below the protocol's own 6-of-8 convention*.
>
> **May not be said:** anything in the directional language of the two
> branches above. The result is reported as unresolved, with its interval.

### What is true in every branch

* The checks I1–I12 ran on every unit, and their outcomes are reported
  with the results — including any unit they invalidated.
* The frozen package and this run's artefacts are reported with their
  hashes.
* **Neither branch establishes Level 2.** V6 contributes evidence toward
  the foundation Level 2 needs; it does not satisfy Level 2's broader
  requirements.

---

## 7. The constraints that are not choices

To be recorded in the preregistration as given, not debated:

1. the read-back is valid only at the frozen horizon (6), and the
   executor refuses an acquisition budget above it;
2. the decoder is bound to one trained checkpoint and one 14-cell codebook;
3. the ALS's native cue addressing is the only route that reaches the
   resource;
4. the seed band is disjoint from the Icarus protocol base, the G2/G3 VAL
   space and the M1 demonstration base;
5. the checks I1–I12 run on every unit, and an invalidated unit is
   excluded from the claim **and** counted as a failure;
6. the plan is read from the preregistration, and the gate and the
   executor must read the same one;
7. the execution requires an authorization record; the CLI refuses to run
   without one;
8. **D2 remains separate.** Nothing in V6 countersigns `window_hops=2` for
   the M1 harness, and nothing changes the substrate's default. V6
   preregisters its own window (decision 3e).

---

## 8. The recommendation, and the forks that are the owner's

**The recommended protocol in one line.** A four-arm, paired-by-cell,
n=8 content-specificity experiment on the ALS's native addressing at the
frozen horizon, with one pre-registered primary contrast
(`shuffled` vs `intact`), a three-way decision rule fixed in advance, and
the V6 checks I1–I12 run on every unit.

**This is what was settled (D5), and it is now the preregistration:**
`docs/M1_STAGE3_V6_PREREGISTRATION.md` and
`results/m1_stage3_v6/preregistration.json`, with the gate suite that
checks the protocol's readiness in `src/m1/v6_gates.py`.

**The four forks, settled by the owner on 2026-11-20 (D5):** the content
question; the four-arm family; `window_hops=2` with n=8 per arm; and the
decision rule and conclusion vocabulary as drafted. The measurement that
changed the replicate structure (§5f) was made after the forks were
taken, and it changed the design's implementation of "n=8", not the
owner's decision.

**The four forks only the owner can settle:**

| Fork | The options |
|---|---|
| **F1** | is the primary question the content question (recommended), or the task-level question, or both with the content question primary? |
| **F2** | which arm family — the recommended four, or the v5.1 seven with the task-level endpoints retained? |
| **F3** | V6's `window_hops` — 2 (which depends on D2 being resolved), or 1 (the substrate default) — and the n per arm |
| **F4** | the decision rule's thresholds, and the conclusion vocabulary in §6 — accepted as drafted, or amended |

**What happens once these are settled.** The gate suite is written against
the preregistration; the preregistration is frozen; the execution is
independently authorized; and the run produces a result whose permitted
conclusions were fixed before it happened.

---

## 9. The record this brief will produce

When the owner settles the four forks, the decisions become **D5** in
`docs/SIR_DECISIONS_REGISTER.md`, the brief's §1–§6 become the
preregistration's scientific sections, and §7 becomes its constraints
section. The V6 gate suite is then written against that preregistration —
which is the first artefact in this project whose *scientific* content was
decided before the code that would implement it.
