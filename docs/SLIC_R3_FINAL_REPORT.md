# SLIC-R3 — final report and freeze

**R3 is complete: an authorized, reproducible diagnostic experiment.** Its scientific question is
answered within its defined scope. **No production change is justified, and none was made.**

**Freeze manifest:** `results/slic_r3_freeze/FREEZE_MANIFEST.json`, sha256 `b46cc251fa83d9710a2b03afdef394d29f017d1a60708429f79e5d090dcf3444`
(36 artefacts across 5 sections). Re-verify anytime with
`python scripts/slic_r3_freeze_check.py --check`.

## 1. Authorization status of the two evidence sets

| evidence set | status |
|---|---|
| `results/slic_r3_run_authorized/` — the **D24 repeat** | **authorized** (`authorization/slic_r3_reauthorization_2026-11-25.json`, D24, executor `4f6e99cb…`) |
| `results/slic_r3_run/` — the **original run** | **UNRESOLVED** — the D24 repeat does **not** retroactively authorize it; its evidence is retained byte-identical |

Both sets are inside the freeze. The freeze checker asserts both statuses, so a silent re-grant or
a silent status change would be detected.

## 2. The scientific result

| mechanism | cases | interpretation |
|---|---:|---|
| `NO_INFERENCE_ROUTE` | **15** | neither polarity had candidate inference rules |
| `POLARITY_ASYMMETRY` | **20** | the complementary polarity had candidates; the requested polarity did not |
| `DERIVED` | 36 | control cases were already derivable |
| `RULE_BODIES_UNSATISFIED` | **0** | no cases classified this way |
| `CHAIN_CONSTRUCTION` | **0** | no observed chain-construction defects |

Endpoints Q1–Q7 all pass on the repeat's own evidence; the repeat's own three-process
repeatability is 1.0; the null arm is 71/71 `Uncertain`; Q4 shows 71/71 semantic certificate
digests identical to R2's frozen record, so the production mechanism was never touched.

**The conclusion, stated at its proper width:** within *this* investigated population and
taxonomy, SLIC's observed completeness obstacles were concentrated in **candidate-route
availability** and **polarity asymmetry**, rather than in observed rule-satisfaction or
chain-construction failures.

**What the zero counts mean:** they are meaningful *within this population and taxonomy*. They do
**not** establish that those failure mechanisms cannot occur elsewhere.

**Selected population versus prevalence:** Group A was selected as the negated failures whose
complement has candidate rules, so `POLARITY_ASYMMETRY` there is guaranteed by the selection
criterion. The result **validates the classification**; it does **not** establish the prevalence
of polarity asymmetry in an unselected population.

## 3. What R3 does not establish

- that 28.2% of the population is a **recoverable accuracy improvement**;
- that complementary inference would **successfully derive** the missing conclusions;
- that **production reasoning should change**;
- that R1's conservative soundness would **survive** a new inference mechanism;
- unified SiR cognition or a general reasoning capability.

The counterfactual remains a **diagnostic upper bound only**: 20 of 71 units (28.2%) would carry a
different judgment if the blocking premises were available. Nothing was applied, and no mechanism
was changed.

## 4. The correction that remains part of the record

R2's report and incident note said "for **25** of those 35" negated-query failures the complement
has candidate rules. That figure conflated two denominators — 25 is the count over the 57
`NO_CANDIDATE_RULE` failures; for the **35 negated-query** failures the correct figure is **20**.
R3 confirmed the corrected figure by a second measurement route. The correction stays visible in
the R2 report, the R2 incident note, the decisions register and the R3 protocol document. **R2's
taxonomy and results were never rewritten.**

## 5. Reproducibility, as recorded

71/71 agreement on the semantic certificate digest, polarity mechanism, answer, judgment,
classification, retained R2 cause, verification status, reason code and promotion digest; unit id
sets identical. The raw certificate digest agrees on 42/71, and the 29 differences are fully
telemetry-attributable — computed from the evidence, not assumed. Reproducibility was reported
separately and **satisfied no endpoint**.

## 6. What is frozen

- the protocol package: preregistration `a9e537ec…`, unit manifest `78be0b49…`, provenance;
- the implementation modules: executor, analyser, protocol generator, validation suite,
  reproducibility comparator, R3 harness, R3 polarity module, and the reused R2 runner and
  diagnostics module;
- **both** evidence sets, file by file;
- **both** authorization records;
- the two conclusions carried forward: the original run's `UNRESOLVED` status and the repeat's
  authorization.

## 7. What comes next — and what does not

A successor experiment is a legitimate research question, but it is **separate and unauthorized**.
See `docs/SLIC_R4_PROPOSAL.md` for the design the owner prescribed. **No R4 code, protocol or
execution exists.**
