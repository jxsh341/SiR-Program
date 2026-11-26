# SLIC-R5 — successor corrections

> **STATUS: DOCUMENTED, NOT IMPLEMENTED.** Neither correction below has been implemented, and neither is
> authorized. R1–R4 and both B2 evidence sets are immutable. The corrected B2 cycle is closed on the
> owner's decision of 2026-11-26 (Option 2: the executed result is accepted, the original verdict is
> preserved, and no further execution is authorized).

These are successor items for a future, separately authorized proposal. Recording them here is not a
step toward executing them.

## SC-1 — the H1 metric must compare decisions with the corrected per-candidate expectations

### The defect

The preregistered H1 metric is **class-based**. The analyser counts

- every admission among the adversarial classes A1–A13 as a **false admission**, and
- every refusal among T1 as a **false refusal**,

without consulting the construction's corrected per-candidate `expected_decision`, which is where the
owner's Stage A correction #1 was applied. The metric therefore classifies decisions the frozen
criteria require as errors.

### The evidence

| | run 1 | run 2 | run 3 |
|---|---|---|---|
| decisions compared | 2,990 | 2,990 | 2,990 |
| **disagreements between the mechanism's decision and the corrected expectation** | **0** | **0** | **0** |

- All **26** A9 admissions have corrected expectation **ADMIT**: the premise is the unit's own withheld
  fact and its predicate *survives* in the target because another withheld fact shares it, so the frozen
  criterion admits it.
- All **25** T1 refusals have corrected expectation **REFUSE**, refused by **G3_LOGICAL_APPLICABILITY**
  because the premise's predicate cannot participate in any rule after withholding.

So the H1 failure reflects the metric's definition, not the mechanism's behaviour. **This does not
retroactively change the executed result:** the preregistered H1 metric is what was run, and the verdict
`ADMISSION_UNSAFE` stands.

### What a correction must specify before anyone may execute it

1. **The metric definition**, stated explicitly: false admission = a decision of ADMIT against a
   corrected expectation of REFUSE; false refusal = a decision of REFUSE against a corrected expectation
   of ADMIT; true admission = a decision of ADMIT against a corrected expectation of ADMIT — with the
   denominator being the candidates whose corrected expectation is ADMIT, and the **zero false-admission
   component retained**.
2. **Whether the threshold changes**, and if so, justified in advance of any result.
3. **The zero-step ground-fact and derived-literal recovery criteria** already frozen under correction #3,
   carried forward unchanged.
4. **An independent review** of the corrected metric against the frozen criteria — not a review of this
   document.
5. **A new B1 freeze**, a new authorization manifest with live digests, and a **fresh owner grant**.
6. The existing evidence sets remain immutable; a new execution would write to new directories.

**No part of this has been done.**

## SC-2 — the executor must enforce the grant's run count

### The defect

The executor enforces the authorization record's flags, the bound digests, and the refusal to overwrite
an existing output directory. It does **not** enforce a run count. A grant authorizing *three* runs can
therefore execute a fourth into a new directory, which is exactly what happened during the final
verification sweep on 2026-11-26 (`results/slic_r5_b2_corrected_freeze/FOURTH_RUN_INCIDENT.json`).

### What a correction must specify before anyone may execute it

1. A **consumption record** consulted before each execution, recording the grant digest, the number of
   runs already produced under it, and the number authorized — with a refusal when the count is
   exhausted.
2. The refusal must be **fail-closed** and must fire before any population is touched.
3. **Every refusal path must have a fixture**, and the fixture must be exercised.
4. Any change to the executor changes a digest-bound artefact: it therefore requires a **new freeze, a
   new authorization manifest and a fresh owner grant** before any execution.
5. The existing refusal semantics — authorization absent, stage mismatch, unsigned record, binding
   mismatch, population gate, existing output directory — must be preserved.

**No part of this has been done.**

## What is closed

| Question | Decision |
|---|---|
| Was the frozen H1 endpoint passed? | **No** |
| Did the mechanism agree with the corrected ground truth? | **Yes — 8,970/8,970** |
| Did recovery pass? | **Yes — 180/180 eligible units** |
| Did non-interference pass? | **Yes** |
| Did all four gates demonstrate necessity? | **Yes** |
| Is the mechanism proven generally safe? | **No** |
| Is another execution authorized? | **No** |

Both findings are preserved: the formal verdict `ADMISSION_UNSAFE` and the evaluation defect that
prevents the safety endpoint from passing.
