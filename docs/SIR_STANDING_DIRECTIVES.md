# SiR — standing directives and project status

**Recorded 2026-11-25.** Source: the project owner's acceptance of the frozen R3 baseline
(`1f538e1`) and the accompanying directive. These directives are **binding** on subsequent work
and exist so that a later session cannot reopen a closed question or inherit an authorization it
was not granted.

## 1. Project status at acceptance

| area | status |
|---|---|
| SLIC-R1 | completed and frozen |
| SLIC-R2 | completed and frozen |
| SLIC-R3 original execution | **authorization unresolved** (scientifically characterized; evidence retained byte-identical) |
| SLIC-R3 D24 repeat | **authorized and completed** |
| SLIC-R3 final freeze | **PASS — `1f538e1`**, manifest `b46cc251fa83d971…` |
| V6 freeze | intact |
| SLIC-R4 | **proposal only; unauthorized** |
| SLIC-R4 Stage B execution | **closed** — `DISCOVERY_ONLY_NO_VALID_DERIVATION` in all three runs; **H1 supported, H2 not supported** |
| SLIC-R4 final freeze | **PASS — `ad7f086128f37c40…`** |
| production inference changes | **not authorized** |
| additional-premise research | new question; **unauthorized** |

## 2. Standing directives

0. **R4 IS CLOSED.** It answered its scientific question within its defined scope: **H1 supported, H2 not supported** — under the specified rule set, premises, inference semantics and execution assumptions, production reaches its least fixed point, so the investigated completeness obstacles are **not** explained by interrupted search. The completeness obstacle is **representational**, not an engineering/search limitation. Do not reopen R4 either: its three independent runs, their separate analyses, all four implementation freezes and the tooling-interruption disclosure are frozen at `results/slic_r4_final_freeze/FREEZE_MANIFEST.json`, re-verifiable with `python scripts/slic_r4_final_freeze_check.py --check`.
1. **Do not reopen R3.** It has reached a proper scientific and procedural stopping point. R3's
   evidence, implementation, protocol and both authorization records are frozen and must not be
   modified. The freeze checker also asserts the two authorization statuses, so neither the
   original run's `UNRESOLVED` status nor the repeat's authorization can be changed silently.
2. **R4 begins from the frozen proposal** (`docs/SLIC_R4_PROPOSAL.md`), **not** by modifying R3's
   evidence or implementation.
3. **Production inference changes are not authorized.** Any future proposal for one is a separate
   authorization step, not a side effect of an experiment.
4. **Even a successful R4 would establish only the evaluated shadow pathway's properties** — it
   would not automatically justify a production change.
5. **The next research question is where sound additional premises could come from** (external evidence / cross-context evidence with strict provenance / learned knowledge with established validity and scope). It is a **separate research proposal, not an extension of R4's experimental claims**, and it remains **unauthorized**. A **closed-world reading of negation is not an optimization**: it changes inference semantics and could introduce unsound conclusions under the existing assumptions.
6. **R4's boundaries, as accepted**: selection-bias separation (a separately specified unselected
   sample is required for any prevalence claim); discovery and evaluation reported separately;
   non-interference required (shadow conclusions must never enter the derivation set, the
   trust-gate promotion path, or production decisions).

## 3. Evidence conventions that remain in force

- **An expired decision window is not permission.** A change to an authorization-bound digest
  means STOP; a fresh authorization is required, not a ratification by implication.
- **Semantic equivalence is not authorization equivalence.** This is why the original R3 run
  remains `UNRESOLVED` despite the crash fix being provably semantics-preserving.
- **A measurement correction stays visible.** The corrected R2 figure — **20 of 35**
  negated-query failures, not 25 — must remain visible in the record so later interpretations do
  not obscure an earlier correction.
- **Selected-population findings are not prevalence claims.** R3 validated a classification; it did
  not measure prevalence.
- **Reproducibility is reported separately from endpoint satisfaction** and is never a substitute
  for an endpoint.

## 4. The milestone as recorded

> SiR now has a reproducible, frozen diagnostic account of a specific class of
> reasoning-completeness obstacles, alongside a separately bounded experiment for investigating
> them.
