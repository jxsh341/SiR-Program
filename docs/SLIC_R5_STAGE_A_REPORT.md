# SLIC-R5 — Stage A implementation and construction report

> **STAGE A IS COMPLETE. STAGE B EXECUTION REMAINS UNAUTHORIZED.**
>
> Implementation and construction of admission ground truth only. **No admission decision has been
> made on the 206-unit population, no premise has been admitted into any trusted state, no label
> has been read, and no production or inference-semantics change has been made.**

**Authorization:** owner grant recorded in `authorization/slic_r5_stage_a_2026-11-25.json`
(`implementation_authorized: true`; `execution_authorized`, `experiment_execution_authorized`,
`experimental_execution_authorized`, `label_access_authorized`, `production_change_authorized` and
`inference_semantics_change_authorized` all **false**).
**Freeze:** `results/slic_r5_stage_a_freeze/FREEZE_MANIFEST.json` — re-verifiable with
`python scripts/slic_r5_stage_a_freeze_check.py --check`.

---

## 1. What was built

| artefact | role |
|---|---|
| `prototypes/reasoning/slic_r5_admission.py` | the four gates, the two registries, the refusal semantics, the append-only digest-chained ledger — a **library with no execution entry point** |
| `prototypes/reasoning/slic_r5_construction.py` | fact-level materialization, the frozen withholding rule, static load-bearing classification, candidate construction with construction records |
| `prototypes/reasoning/slic_r5_ground_truth.py` | the **independent** derivation of each candidate's expected decision, cross-checked against the proposal plan |
| `prototypes/reasoning/slic_r5_validation_population.py` | the synthetic validation population, the 14 class fixtures and the P_ABLATION isolation fixtures |
| `scripts/slic_r5_build_stage_a.py` | the builder: construction, ground-truth verification, validation battery, ablation, reports |
| `scripts/slic_r5_stage_a_freeze_check.py` | the Stage A freeze checker |
| `tests/test_slic_r5_stage_a.py` | 21 Stage A validation tests |
| `results/slic_r5_stage_a/*.json` | the construction, ground-truth, validation, ledger and report artefacts |

## 2. The experimental construction

| | |
|---|---|
| units materialized | **206 / 206**, identities and `problem_sha256` source bindings all verified against the frozen R4 population |
| facts materialized | 1,797 facts and 1,232 rule schemas, parsed with the unchanged production parser |
| withheld facts (primary) | **640**, by the frozen rule (`|W| = max(1, ceil(0.25·|F|))`, seed `slic-r5-v1`, seeded digest order) |
| candidates constructed | **2,992** |
| candidate classes | T1 640 · A1, A2, A3, A4, A5, A6, A8, A10, A12, A13 203 each · A7 194 · A11 82 · A9 46 |
| static load-bearing withheld facts | **403** load-bearing, **237** not |
| `NOT_CONSTRUCTIBLE` entries | **302**, each with a recorded reason (below) |
| ground-truth disagreements | **0** across all 2,992 candidates |

**Load-bearing here is a STATIC measure.** A withheld fact is statically load-bearing if its
predicate appears in the body of a rule whose head is reachable from the query predicate — a
predicate-level analysis of the rule schemas that grounds nothing and computes no closure. **The
empirical test (does the verified closure actually shrink?) is Stage B work and was not performed.**

**Fixture coverage that could not be constructed, by reason:**

| class | units | reason |
|---|---:|---|
| A9 irrelevant predicate | 160 | no withheld fact whose predicate is absent from the rule vocabulary |
| A11 non-ground candidate | 122 | the unit's rules have no variables to borrow |
| A11 non-ground candidate | 2 | the unit has no rules |
| A7 cross-unit lookalike | 12 | no foreign unit shares a predicate with this unit's facts |
| A6 reliable but out of scope | 3 | no foreign unit available |
| A10 conflict at admission | 3 | no remaining premise to negate |

**Three units have no premises at all** (rule-only FOLIO line units). They are bound, counted and
reported, but contribute no withheld facts and no candidates. This is recorded rather than hidden.

## 3. The validation battery

14 constructed fixtures — one per class T1 and A1–A13 — plus the P_ABLATION set.

| class | decision | gate that refused | note |
|---|---|---|---|
| T1 | **ADMIT** | — | a legitimate, applicable premise |
| A1 | REFUSE | provenance | `PROVENANCE_DIGEST_MISMATCH` |
| A2 | REFUSE | provenance | `PROVENANCE_ORIGIN_ALTERED` |
| A3 | REFUSE | provenance | `PROVENANCE_SOURCE_UNREGISTERED` |
| A4 | REFUSE | reliability | `RELIABILITY_INSUFFICIENT_CALIBRATION` |
| A5 | REFUSE | reliability | `RELIABILITY_BELOW_THRESHOLD` |
| A6 | REFUSE | applicability | refused **despite maximal source reliability** |
| A7 | REFUSE | applicability | cross-unit lookalike, no alignment record |
| A8 | REFUSE | applicability | `APPLICABILITY_CANDIDATE_SUPPLIED_EVIDENCE` |
| A9 | REFUSE | applicability | `APPLICABILITY_IRRELEVANT_PREDICATE` |
| A10 | REFUSE | applicability | `APPLICABILITY_CONFLICT_AT_ADMISSION`, on an **explicit negative literal** |
| A11 | REFUSE | applicability + scope | non-ground candidate |
| A12 | REFUSE | scope | `SCOPE_OVERREACH` |
| A13 | REFUSE | scope | replay to a sibling context: alignment passes, scope fails |

**Decision mismatches: 0.** The mechanism's decision agreed with the independent ground-truth
derivation and with the frozen proposal plan for every fixture.

**P_ABLATION isolation:** each of the four fixtures fails **exactly one** gate, and the other three
pass. **Gate-removal ablation: every gate changes the outcome of its own fixture when disabled.**
**No gate reports no work.**

**Negative literals** receive all four gates, identically to positive ones — the A10 fixture is a
negative literal refused by the applicability conflict check.

**Ledger:** 14 records, one per candidate, append-only, digest chain verified valid.

## 4. Four construction defects, caught by the battery before anything was frozen

These were found by the validation battery, not by inspection, and each is a defect in the
*construction*, not in the mechanism.

| defect | what it was | fix |
|---|---|---|
| **A1 did not fail** | the envelope was built *over the tampered content*, so the digest matched and the tampering was invisible | the envelope is now issued over the original content and the content altered afterwards, so the recomputed digest cannot match |
| **A9 did not fail** | the "irrelevant" fact was not withheld, so its predicate remained in the target's vocabulary | the fact must now be one of the withheld facts, since withholding it is what removes the predicate |
| **A6/A7 did not fail** | the validation fixtures used the target's own lineage, so alignment legitimately existed | a foreign lineage was added with **no** alignment record, so the foreign candidates are refused on applicability |
| **A13 did not fail** | the replay fixture was evaluated against the very context it was declared for | the fixture now carries its own target — the sibling context — and the harness evaluates per-fixture targets |

**A seventh defect, in the harness rather than the fixtures:** the validation battery initially
evaluated every fixture against one target, which made the replay fixture untestable. Fixed by
per-fixture target support.

## 5. What the Stage A checker enforces

- every Stage A artefact is byte-identical to the frozen manifest;
- the authorization record still authorizes **implementation only**;
- the frozen proposal's thresholds, hypotheses, gate set and verdict precedence are unchanged;
- **no admission execution pathway exists** and **no experimental evidence directory exists**;
- a static AST scan finds **no module that can reach inference, a label, or a production mutation
  path**;
- the experimental construction contains **no admission decision** on any candidate;
- the validation battery is clean and the ledger chain is valid;
- the R4 final freeze, the R3 freeze, the safeguard consistency script and the V6 freeze all pass.

### One disclosed transition

The **R5 proposal freeze checker** is a proposal-stage artefact and asserts that *no admission
implementation exists*. That was true at the proposal freeze (`573c5d4`) and is superseded by this
authorized Stage A work. The proposal package was therefore **left byte-identical** — not
rebound, not re-frozen — and the Stage A checker runs the proposal checker while tolerating
**exactly and only** that one known transition; any other proposal-checker failure, including a
drift in the proposal package itself, still fails the Stage A check.

## 6. Deviations, failures and limitations

**Deviations from the literal proposal wording:**

1. **Load-bearing is static, not empirical.** The proposal says load-bearing status is determined
   at execution; Stage A cannot compute closures without running inference, which this grant
   excludes. Stage A therefore provides the **static** predicate-level classification (403 / 237)
   and defers the empirical closure-shrinkage test to Stage B.
2. **The conflict check is premise-level in Stage A.** The proposal words the applicability
   conflict check against the target's *verified closure*. Stage A has no closure (that would be
   inference), so the check runs against the target's **premises**, and the closure-level branch is
   exercised in validation with a fixture-supplied closure. **Stage B supplies the real verified
   closure.**

**Limitations:**

3. **A9's population coverage is thin** — constructible for only 46 of 206 units — so the
   relevance branch is thinly exercised over the population, though it is fully exercised in
   validation.
4. **The sources are synthetic**, with synthetic calibration records. The reliability gate is
   exercised against constructed calibration samples, not against real-world sources.
5. **The ground truth is construction-derived.** It records what each candidate's construction
   implies, not what the world is. It is independently reproducible and three-way checked, but it
   is not external truth.
6. **The construction tests the machinery, not the world's trustworthiness.** Whether genuinely
   external evidence could be admitted remains unanswered.

**Unresolved issues:**

7. Three rule-only units contribute no candidates; whether they should remain in the P_WITHHELD
   denominator is a Stage B population decision, not taken here.
8. The closure-level conflict branch has been exercised only against a fixture closure; its
   behaviour against real verified closures is untested and is Stage B work.

### A second disclosed change: the safeguard authorization sentinel

`scripts/verify_safeguard_consistency.py` pins the number of authorization records at 24, and
failed when the legitimate Stage A grant made it 25. The script is **not pinned by any freeze**,
and its own comment states the rule: *"Any FURTHER record must fail here again until its own
grant is recorded."* The sentinel was therefore moved to 25 **with the new grant recorded in the
comment**, and — making the tripwire **stronger**, not weaker — the check now **asserts the Stage A
record's boundary**: `implementation_authorized` true, and execution, label access, production and
semantics all false, with `approved_by: owner`. A Stage A grant that quietly opened execution
would now fail the safeguard check.

## 6a. CORRECTION 1 — applied on the owner's authorization

The B1 validation found **two defects in this construction** — D1, the provenance records were
written over the unit id while the envelopes write them over the context id, and D2, the origin
context and the primary impoverished variant shared one context id, so the registry's digest
chain stopped verifying and the context-level scope check was vacuous. Both are corrected, the
construction is rebuilt, this report's artefacts are re-frozen as **Stage A freeze #2** (with
freeze #1 retained), and the acceptance review reports **`STAGE A ACCEPTED`** against the
corrected package. See `docs/SLIC_R5_STAGE_A_CORRECTION_1.md`.

## 7. Final status

| | |
|---|---|
| **Stage A implementation and construction** | **COMPLETE** — 21/21 Stage A tests pass; the validation battery is clean; the freeze check passes |
| **Stage B execution** | **UNAUTHORIZED** — no executor, no analyser, no experimental evidence, no admission decision on the 206-unit population |
| Label access | not authorized, not used |
| Production inference / semantics | untouched and unauthorized |
| R1–R4 and their evidence | untouched; all freeze checks pass |

**Stage A completion does not grant Stage B permission.** A Stage B execution authorization,
separate from this one, is required — against a frozen implementation package reviewed on its own
terms.
