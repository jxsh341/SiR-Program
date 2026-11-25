# SLIC-R5 — CORRECTION 1: the Stage A construction defects, found by the B1 validation

> **THE OWNER AUTHORIZED THE CORRECTION. Stage A was corrected, re-frozen, re-reviewed and
> re-accepted; B1 was re-validated and re-frozen. Stage B2 execution remains UNAUTHORIZED.**

## What the B1 validation found

The Stage B1 validation ran the admission mechanism end to end against a constructed population
and exposed **two defects in the frozen Stage A construction**, both in the context registry in
`prototypes/reasoning/slic_r5_construction.py`.

**D1 — the provenance records could never match.** The registry wrote each context's
`origin_record` over the **unit id**, while the candidate envelopes wrote it over the **context
id**. A candidate's provenance evidence therefore could never match the registry.

**D2 — one context id named two contexts.** `context_id(unit, "primary")` returned the same string
as `context_id(unit)`, so the origin context and the primary impoverished variant shared one id.
The registry is keyed by id, so one record silently overwrote the other and the digest **chain**,
built over all records, no longer verified. It also made the **context-level scope check vacuous**:
every envelope declared the target's own id, so the check could never fire — the same class of
defect as R2's INC-7, where a passing guard tested nothing.

## The impact, had the experiment run

| | experimental population | synthetic validation population |
|---|---:|---:|
| candidates whose provenance evidence cannot match | **2,992 / 2,992 (100%)** | 24 / 24 |
| units with a colliding context id | **206 / 206 (100%)** | 2 / 2 |

**Every candidate — including all 640 T1 — would have been refused on provenance.** The
true-admission rate would have been **0**, H1 would have failed as a **false negative**, and the
scope gate would have silently tested nothing.

**Why Stage A's own validation missed it:** the Stage A battery built **its own** contexts with a
matching convention, so it never exercised the experimental construction's context-building path.

**Why the mechanism still behaved correctly:** the registry's chain check failed **closed**, so
every candidate was refused rather than admitted. The mechanism was right; the data was wrong.

## The corrections

1. **D1** — the registry's origin record is now written over the **context id**, matching the envelope convention.
2. **D2** — the primary variant now has the distinct id `ctx:<unit>:primary`, so every context id names exactly one context and the scope check becomes meaningful.
3. **D3** — the Stage A test that asserted, as a stage-scoped condition, that no admission executor or analyser exists, is now stage-aware: an implementation may exist under an authorized grant, while an **experimental run** may never exist without a Stage B2 execution authorization.

## The interim measure, and its removal

While the correction was pending, the B1 executor applied two **documented interim
normalisations** — the origin-record convention and the id de-duplication — so the pipeline could
be validated, and it recorded both counters in every run's log. The analyser flagged them as
integrity failures, so the validation verdict was `EVIDENCE_INVALID` rather than a pass: the
defect was reported, never hidden behind the normalisation.

**Both normalisations have now been removed.** The executor performs a **pure consistency check**:
a candidate whose provenance evidence cannot match its registry is now a genuine defect and stops
the run, and a context id naming two contexts stops the run.

## The result after the correction

| measurement | before | after |
|---|---:|---:|
| D1 — candidates whose provenance evidence cannot match | 2,992 / 2,992 | **0** |
| D2 — units with a colliding context id | 206 / 206 | **0** |
| designed forged-origin fixtures still mismatching | — | 203 (by design, counted separately) |

The Stage A construction was rebuilt, the validation battery re-run (**17/17, 0 mismatches, 0
isolation failures, no gate reporting no work**), the acceptance review re-run against the
corrected package (**all six sections PASS — `STAGE A ACCEPTED`**), and Stage A freeze **#2**
issued with freeze **#1 retained** as a historical record.

The B1 re-validation against the corrected construction now reports **`ADMISSION_INCOMPLETE`** with
**no integrity failures**: H2, H3 and H4 pass, H1's false-admission component passes with **zero
false admissions**, and H1's true-admission threshold is reported as **not evaluable at the
validation population's size of two** — the Wilson lower bound of 0.90 needs at least **n = 35**,
and the preregistered criterion stands unchanged for the experimental population's 640 T1
candidates. B1 freeze **#2** was issued with freeze **#1 retained**.

## What did not change

No threshold, hypothesis, verdict rule or denominator was touched. No label was read. No
production inference or semantics change was made. **No experimental measurement was performed**:
no closure was computed for the 206-unit population and no admission decision was made on it.

## Where this leaves Stage B2

The B1 freeze checker's readiness dimension is now **derived from the measured impact** rather
than hardcoded, so a stale readiness claim is impossible, and it reports
`READY_FOR_A_STAGE_B2_AUTHORIZATION` — describing **the fitness of the frozen construction only**.
**A Stage B2 execution authorization is still required: readiness is not permission.** The Stage
B2 request remains unsigned, unflagged and with its placeholders unresolved.
