# SLIC-R5 — consolidated Stage A acceptance review

> **VERDICT: STAGE A ACCEPTED.** The implementation is accepted as complete.
>
> **STAGE B EXECUTION IS NOT AUTHORIZED.** A separate, explicit owner grant is required, and it
> **cannot be inherited from Stage A**.

**Reviewed commit:** `45696da` (Stage A implementation and construction).
**Review artefact:** `results/slic_r5_stage_a_acceptance/ACCEPTANCE_REVIEW.json`.
**Re-runnable:** `python scripts/slic_r5_stage_a_acceptance_review.py`.

The review is mechanical, not narrative: each section is executed against the live files and
reports PASS or FAIL. The review found and closed one real gap before acceptance.

---

## 1. What the review covered, and what it found

| section | result | what it verified |
|---|---|---|
| **A — baseline integrity** | **PASS** | the reviewed commit is an ancestor of HEAD, the working tree is clean, and all 14 Stage A artefacts are byte-identical to the Stage A freeze manifest |
| **B — gates and refusal semantics** | **PASS** | all four gates, every refusal code mapped to the correct gate, every candidate evaluated by all four gates with no short-circuit, and the decision rule (ADMIT iff no gate fails) consistent for every fixture |
| **C — ground-truth reproducibility** | **PASS** | the expected decision of all **2,992** candidates was **re-derived independently** from their construction records and compared against the frozen proposal plan — **0 disagreements** |
| **D — coverage and P_ABLATION** | **PASS** | per-class population instances and `NOT_CONSTRUCTIBLE` reasons, a validation fixture for every class, and P_ABLATION isolation plus gate-removal ablation |
| **E — the two disclosed changes** | **PASS** | the proposal package is byte-identical (8 artefacts, 0 drift), the proposal checker fails on **exactly and only** the known transition, and the safeguard sentinel stands at 25 while **asserting the Stage A record's boundary** |
| **F — limitations and denominator treatment** | **PASS** | all four limitations are recorded in the report, the three rule-only units are identified, and the denominator decision is made — before execution, with no result visible |

## 2. The one gap the review found, and closed

**Three implemented refusal codes had never been exercised by any fixture:**
`PROVENANCE_ENVELOPE_MISSING`, `PROVENANCE_ORIGIN_UNKNOWN` and `SCOPE_DOMAIN_MISMATCH`.

They are now covered by three additional validation fixtures, in the **existing class families**
(A1, A2, A12) so the **frozen population class taxonomy is untouched**, with their construction
kinds cross-checked by the independent ground-truth table. The acceptance review now **requires
every declared refusal code to be exercised**, and records the one alias explicitly — the
mechanism emits `NON_GROUND_CANDIDATE` for the protocol's `SCOPE_GRANULARITY_VIOLATION` — rather
than treating it as coverage.

**Coverage after the fix:** 17 validation fixtures, **0 decision mismatches**, all four gates
exercised, every gate demonstrably doing work, ledger chain valid.

## 3. Gate and refusal coverage

| gate | declared codes | exercised |
|---|---|---|
| **G1 provenance** | 5 | `PROVENANCE_DIGEST_MISMATCH`, `PROVENANCE_ORIGIN_ALTERED`, `PROVENANCE_SOURCE_UNREGISTERED`, `PROVENANCE_ENVELOPE_MISSING`, `PROVENANCE_ORIGIN_UNKNOWN` — **5/5** |
| **G2 reliability** | 2 | `RELIABILITY_INSUFFICIENT_CALIBRATION`, `RELIABILITY_BELOW_THRESHOLD` — **2/2** |
| **G3 applicability** | 5 | `APPLICABILITY_NO_ALIGNMENT_RECORD`, `APPLICABILITY_MAPPING_INVALID`, `APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE`, `APPLICABILITY_IRRELEVANT_PREDICATE`, `APPLICABILITY_CONFLICT_AT_ADMISSION` — **5/5** |
| **G4 scope** | 4 | `SCOPE_LINEAGE_MISMATCH`, `SCOPE_DOMAIN_MISMATCH`, `SCOPE_OVERREACH`, and `NON_GROUND_CANDIDATE` (the granularity alias) — **4/4** |

**0 unmapped codes · 0 refusal-to-gate mapping errors · 0 decision-rule errors.**

## 4. Population coverage, and where it is thin

| class | instances | coverage | not constructible |
|---|---:|---:|---|
| T1 | 640 | 310.7% (candidates, not units) | — |
| A1–A6, A8, A10, A12, A13 | 203 each | 98.5% | A6: 3 · A10: 3 |
| A7 | 194 | 94.2% | 12 (no cross-unit lookalike) |
| A11 | 82 | 39.8% | 122 (no rule variables) · 2 (no rules) |
| **A9** | **46** | **22.3%** | **160 (no irrelevant fact)** |

**Two classes are thin in the population: A9 (22.3%) and A11 (39.8%).** Both are fully exercised
in validation. This is a coverage limit on what the *population* can say about those two refusal
categories, and it is carried into the Stage B request rather than smoothed over.

## 5. The four recorded limitations, carried forward

1. **A9 coverage is 46/206.** The relevance refusal is thinly exercised over the population, though fully exercised in validation.
2. **Synthetic source calibration.** The reliability gate's *mechanics* are demonstrated; real-world source reliability is not.
3. **The closure conflict branch was exercised only against a fixture closure.** Stage B must establish its behaviour against the **actual verified closure**.
4. **The three rule-only units** — `folio-line-50`, `folio-line-51`, `folio-line-97` — have no premises, so nothing can be withheld.

**And the load-bearing distinction, stated plainly:** the **403 statically load-bearing facts are
not 403 empirically demonstrated closure-dependent facts.** Statically load-bearing means the
withheld fact's predicate appears in the body of a rule whose head is reachable from the query
predicate — a predicate-level analysis that grounds nothing and computes no closure. The empirical
test requires Stage B evidence, and no closure has been computed at Stage A.

## 6. The denominator decision, made before execution

**Decision:** the three rule-only units **remain in the population denominator (n = 206)** and in
P_INTACT, and are **excluded from the P_WITHHELD withheld arm**, which is reported as **n = 203**
units with withheld facts.

**Rationale:** a unit with no premises cannot exhibit the R4 representational limitation, so
including it in the withheld arm would dilute that arm's denominator with units that cannot fail;
excluding it from the population entirely would remove frozen units without a construction reason.

**Reporting requirement carried into Stage B:** the withheld arm must report **n = 203**, and the
three rule-only units must be **listed explicitly in the Stage B report, not omitted**.

**This was decided at acceptance, on construction evidence alone, with no result visible.**

## 7. The exact bindings a Stage B grant must carry

**27 artefacts**, all verified against the live files at review time:

- the **8** frozen proposal-package artefacts (unchanged since `573c5d4`);
- the **14** Stage A implementation and construction artefacts;
- both freeze manifests, the Stage A authorization record, the R4 final freeze manifest, the R4 experimental unit manifest and the R4 final report.

**Two digests can only be filled after implementation:** the executor and the analyser, which do
not exist yet. A Stage B execution grant **must** bind them and verify them against the live
files immediately before execution.

## 8. The Stage B request

`docs/SLIC_R5_STAGE_B_AUTHORIZATION_REQUEST.json` — **prepared, unsigned, every flag false, no
approver.** It records:

- the **inheritance statement**: Stage B must not be inherited from Stage A; the Stage A grant
  authorized implementation only and its record carries `execution_authorized: false`;
- what it asks for: Stage B **implementation** of the executor and analyser against the frozen
  admission library, **and, only after that implementation is frozen and its digests verified**,
  execution of the three independent runs and their independent analyses — with the owner free to
  split it into two grants;
- the **unchanged** hypotheses, thresholds and verdict precedence;
- the **population and denominators**, including the 203/206 decision and the requirement to list
  the three rule-only units explicitly;
- the execution design: three independent runs, separate evidence directories, independent
  analysis per run, no evidence-set merging, **no labels**;
- the **27 bindings** plus the two placeholders;
- the mandatory exclusions and stop conditions;
- the five known limitations carried into Stage B.

## 9. Final status

| | |
|---|---|
| **Stage A implementation and construction** | **COMPLETE AND ACCEPTED** |
| **Stage B execution** | **NOT AUTHORIZED** — the request is prepared, unsigned and unflagged |
| Labels · production inference · semantics | not authorized, not used |
| R1–R4 and their evidence | untouched; all freeze checks pass |

**Acceptance does not authorize Stage B.** A separate explicit owner grant, bound to the digests
above and verified immediately before execution, is required.
