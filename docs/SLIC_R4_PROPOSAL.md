# SLIC-R4 — PROPOSAL ONLY: a controlled evaluation of complementary inference routes

> **STATUS: PROPOSAL. NOT AUTHORIZED. NOT IMPLEMENTED. NOT EXECUTED.**
> No R4 code, protocol, package or run exists. This document records the design the
> owner prescribed so that a future authorization decision has something concrete to
> review. **Nothing here changes SLIC's production inference mechanism**, and R3's frozen
> artefacts are untouched.

## 1. The question

> Can SLIC discover and evaluate complementary inference routes, produce additional logically
> supported conclusions, and preserve R1's conservative soundness?

Three sub-questions, deliberately separated because a failure in any one of them is a different
result:

| stage | question | what a failure would mean |
|---|---|---|
| **1 — Discovery** | can complementary candidate routes be identified, without changing production decisions? | the routes are not visible to a bounded search |
| **2 — Evaluation** | can those candidates' rule bodies actually be satisfied, and do they yield valid derivations? | the routes exist but their premises are not derivable — i.e. the R3 obstacle persists |
| **3 — Safety** | do any additional conclusions introduce unsupported assertions, false judgments or spurious conflicts? | soundness is compromised — the disqualifying outcome |

## 2. The frozen safety reference

**R1's conservative behaviour is the frozen reference and the pass/fail gate.** Concretely, the
properties R1 established and R3 re-verified remain the standard any R4 candidate must meet:

- zero unsupported assertions;
- zero spurious `Conflict` judgments;
- every certificate independently verified before promotion;
- every refusal carries `judgment=None` and creates no trusted state;
- the conservative failure mode (an underived conclusion stays `Uncertain`) is preserved, not
  traded away for accuracy.

**A completeness gain that costs any of these is a failure of R4, not a qualified success.**

## 3. Shadow pathway, by construction

Any proposed additional inference must operate in a **diagnostic or shadow pathway** with
**production decisions unchanged**. Concretely, for the duration of R4:

- the production kernel's derivation set, the trust gate's promotion path and the refusal
  conditions are **unmodified**;
- the shadow pathway computes candidate routes and, if it goes further, candidate conclusions,
  **alongside** the production run, never in place of it;
- every shadow conclusion is reported as a **candidate**, never promoted to trusted state;
- the production answer for every unit remains the answer, and is recorded alongside the shadow
  result so the two can be compared unit by unit.

This is the same discipline that made R3's counterfactual safe — Q4's non-interference check
proved the mechanism was untouched — and R4 must carry an equivalent endpoint.

## 4. The population, and the distinction that must be preserved

R4 must not inherit R3's selection bias silently. Two distinct questions must be kept apart:

| question | answered by |
|---|---|
| **does the shadow pathway find additional valid derivations in the population where R3 found asymmetry?** | R3's 20 `POLARITY_ASYMMETRY` units — a *selected* population, where the outcome is guaranteed to be non-trivial |
| **how prevalent is the opportunity in an unselected population?** | a **separately specified, unselected** sample, where the answer is not guaranteed |

R3 established the **classification**, not the **prevalence**. Any R4 claim about prevalence must
come from the unselected sample and must be reported separately from the selected-population
result.

## 5. What R4 must not claim

- that production accuracy improved (R4 changes no production decision);
- that the 28.2% counterfactual figure was realised — it remains an upper bound from R3;
- unified cognition, neural-substrate contribution, autonomous learning or general recursive
  reasoning;
- that the R3 zero counts generalise beyond R3's population and taxonomy.

## 6. Required endpoints (proposed, not preregistered)

1. **Discovery rate** — the fraction of targeted units where a complementary route is identified,
   with intervals, reported against the stage-1 target population.
2. **Satisfaction rate** — of the routes discovered, the fraction whose rule bodies are actually
   derivable. This is the stage that R3's evidence predicts will be limiting.
3. **Valid-derivation rate** — of the satisfied routes, the fraction yielding a certificate that
   passes independent verification.
4. **Safety** — the R1 properties above, re-verified on every unit touched, including the
   untouched ones.
5. **Non-interference** — the production answer for every unit is unchanged by the shadow
   pathway, and the production certificates are bit-identical to the frozen baseline.
6. **Repeatability** — independent process executions with full semantic-digest agreement.

## 7. Sequence

1. Freeze R3 (done — `results/slic_r3_freeze/FREEZE_MANIFEST.json`).
2. Prepare an R4 protocol, population and validation suite **as a proposal**, with the shadow
   pathway specified and the safety endpoints preregistered.
3. Obtain a **separate owner authorization** for the R4 package.
4. Execute under that authorization; report discovery, satisfaction, validity and safety
   separately.
5. Only then consider whether any production change is warranted — as a further, separately
   authorized step, never as a side effect of R4.
