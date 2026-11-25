# SLIC-R5 — Stage B1 implementation report

> **B1 IMPLEMENTATION: COMPLETE. B1: FROZEN. B2 EXECUTION: UNAUTHORIZED — AND BLOCKED.**
>
> **No experimental measurement was performed under this grant.** No admission decision was made on
> the 206-unit population, no closure was computed for it, no label was read, and no production
> state was modified.

**Authorization:** `authorization/slic_r5_stage_b1_implementation_2026-11-25.json` —
`implementation_authorized: true`, `validation_execution_authorized: true` (the **synthetic**
validation population only), and `execution_authorized`, `experiment_execution_authorized`,
`experimental_execution_authorized`, `label_access_authorized`, `production_change_authorized`,
`inference_semantics_change_authorized` and `b2_execution_authorized` all **false**.
**Freeze:** `results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json` — 19 artefacts, re-verifiable
with `python scripts/slic_r5_b1_freeze_check.py --check`.

---

## 1. What was built

| artefact | role |
|---|---|
| `prototypes/reasoning/slic_r5_executor.py` | the population runner: binding verification, the construction reproduction gate, P_INTACT, P_WITHHELD with the actual verified closure, shadow-only recovery, non-interference, the ledger |
| `prototypes/reasoning/slic_r5_analyser.py` | the endpoint and verdict analyser: H1–H4, Wilson intervals, evidence integrity, the frozen verdict precedence |
| `scripts/slic_r5_b1_validate.py` | the synthetic validation population, the validation run, and the refusal battery |
| `scripts/slic_r5_b1_impact_probe.py` | the data-only impact probe on the experimental construction |
| `scripts/slic_r5_b1_freeze_check.py` | the B1 freeze checker, with two dimensions: B1 integrity and Stage B2 readiness |
| `tests/test_slic_r5_b1.py` | 21 B1 validation tests |

## 2. What the validation exercised

**Every refusal path holds (6/6):**

| path | result |
|---|---|
| no authorization supplied | `REFUSED authorization_absent` |
| **the experimental population under the B1 grant** | `REFUSED experimental_population_not_authorized` |
| a tampered authorization binding | `REFUSED binding_digest_mismatch` |
| an existing evidence directory | `REFUSED output_directory_exists` |
| the analyser without an implementation binding | `REFUSED implementation_binding_absent` |
| the analyser with a wrong implementation digest | `REFUSED implementation_digest_mismatch` |

**The pipeline ran end to end on the synthetic validation population:** the construction
reproduction gate passed; P_INTACT matched its baseline; P_WITHHELD computed the **actual verified
closure** of the impoverished unit and recorded the **empirical load-bearing** flag (2 of 2
withheld facts load-bearing); the closure-level conflict branch fired against that real closure;
the **shadow-only** recovery produced a closure-equivalent, independently verified result; the
non-interference comparisons held; and the ledger covered every candidate exactly once with a
valid digest chain.

**Endpoint status on the validation population:** H2 sound recovery **PASS**, H3 non-interference
**PASS**, H4 gate necessity **PASS**, and H1's **false-admission component PASS (0 false
admissions)**. H1's *true-admission threshold* is reported as
`NOT_EVALUABLE_AT_THIS_POPULATION_SIZE`: the Wilson lower bound of 0.90 needs at least **n = 35**
candidates, and the synthetic population has 2 — the preregistered criterion stands unchanged for
the experimental population's 640 T1 candidates.

**The validation verdict is `EVIDENCE_INVALID`** — not a pass, because of the Stage A defect
below. The mechanism behaved correctly; the *evidence* carries a construction defect.

## 3. Five defects in my own B1 implementation, found by the validation and fixed

| # | defect | consequence if unfixed | fix |
|---|---|---|---|
| 1 | the analyser counted **refusals** as "rejected-premise residue" | a spurious H3 failure and a spurious `ADMISSION_UNSAFE` | residue now counts refused candidates that **reached a trusted store** — refusing many is correct behaviour |
| 2 | the non-interference check compared the **raw** certificate digest | false violations, since the raw digest carries telemetry — the exact effect R4 measured and attributed | the criterion is the **semantic** digest; raw differences are reported with their telemetry fields attributed |
| 3 | the replay fixture was evaluated against its **declared** context instead of its recorded replay target | **2 false admissions** (A13 admitted) and a spurious `ADMISSION_UNSAFE` | each candidate is evaluated against the target its construction record names; the sibling context gets its own premises, vocabulary and verified closure |
| 4 | the shadow recovery mixed the **parsed-literal** form with the **premise** form | the production parser reported `malformed`, so no recovery could be verified | literals are converted back to premise form; the impaired unit is built from the original premise entries with the withheld fact entries removed |
| 5 | the collision and convention counters were not carried into the log | the Stage A defect would have been invisible in the run evidence | both counters travel in every run's execution log and are flagged by the analyser |

## 4. The Stage A construction defect — found by B1, quantified, **not** fixed here

The B1 validation uncovered **two defects in the frozen Stage A construction**, both in
`prototypes/reasoning/slic_r5_construction.py`, which this grant forbids altering.

**D1 — the provenance records cannot match.** The context registry writes each context's
`origin_record` over the **unit id**, while the candidate envelopes write it over the **context
id**. A candidate's provenance evidence can therefore never match the registry.

**D2 — one context id, two contexts.** `context_id(unit, "primary")` returns the same string as
`context_id(unit)`, so the origin context and the primary impoverished variant share one id. The
registry is keyed by id, so one record silently overwrites the other and the digest **chain** —
built over all records — no longer verifies. It also makes the **context-level scope check
vacuous**: every envelope declares the target's own id, so the check could never fire. That is the
same class of defect as R2's INC-7, where a passing guard tested nothing.

**Impact, measured by data checks only (no admission decision, no closure, no inference):**

| | experimental population | synthetic validation population |
|---|---:|---:|
| candidates whose provenance evidence cannot match | **2,992 / 2,992 (100%)** | 24 / 24 |
| units with a colliding context id | **206 / 206 (100%)** | 2 / 2 |

**What would have happened without this validation:** every candidate — including all 640 T1 —
would have been refused on provenance, the true-admission rate would have been **0**, and H1 would
have failed as a **false negative**, while the scope gate would have been silently vacuous.

**Why Stage A's validation missed it:** the Stage A battery built its **own** contexts with a
matching convention, so it never exercised the experimental construction's context-building path.

**Why the mechanism still behaved correctly:** the registry's chain check failed closed, so every
candidate was refused rather than admitted. The mechanism was right; the data was wrong.

**How B1 handled it without touching Stage A:** the executor applies two **documented interim
normalisations** — the origin-record convention and the id de-duplication — so the pipeline could
be validated, and it **records both counters in every run's log**. The analyser flags them as
integrity failures, so the validation verdict is `EVIDENCE_INVALID` rather than a pass. The
defect is reported, never hidden behind the normalisation.

**The fix is two lines in the Stage A construction** — give the primary variant a distinct id
(`ctx:<unit>:primary`) and write the origin record over the context id — but it changes a frozen
Stage A artefact, so it requires **a Stage A correction, a new Stage A freeze, a fresh
authorization, and a B1 re-validation** before Stage B2 can be considered.

## 5. One disclosed binding correction

The prepared B1 request bound the acceptance-review artefact's **transient re-run state**, a
digest corresponding to **no committed state**. The live file and the bytes committed at both the
accepted baseline `d75833c` and the granted commit `9a3b146` are identical to each other and
differ from that transient hash. The owner explicitly confirmed the single-digest correction
before implementation began; the original and corrected digests, the reason and the owner's
confirmation are recorded in the authorization record. The other 28 bindings matched throughout,
and all 14 Stage A freeze artefacts are byte-identical with zero drift.

## 6. Two stage-scoped assertions, handled precisely

- The **Stage A freeze checker** asserts that no executor or analyser exists — true at the Stage A
  freeze, superseded by this authorized implementation. Its package is byte-identical and it is
  run, but only that known transition is tolerated; any other failure still fails the B1 check.
- The **safeguard authorization sentinel** moved from 25 to 26 with the new grant recorded in its
  comment, and now **asserts the B1 record's boundary**: implementation and the synthetic
  validation population true, with execution, label access, production, semantics and B2 closed.

## 7. Limitations

1. The validation population is **2 synthetic units and 24 candidates**. It demonstrates the mechanism's behaviour and the fail-closed architecture; it does not exercise the population-level endpoints, and H1's threshold component is explicitly not evaluable there.
2. The B1 executor's **two interim normalisations** exist only to validate the pipeline against malformed input; they must be removed once the Stage A construction is corrected, and the B1 validation re-run.
3. The defect impact probe is a **data check**. It counts what the construction would do; it does not predict the experiment's outcome beyond the refusal mechanism that is already proven.
4. The A9 and A11 population coverage limits, the synthetic calibration and the construction-derived ground truth all remain as recorded at Stage A.

## 8. One open item left untouched, deliberately

`tests/test_slic_r5_stage_a.py::test_s14_no_admission_execution_pathway_or_evidence_exists` now
fails. It asserts, as a **stage-scoped** condition, that no admission executor or analyser exists —
true at the Stage A freeze and superseded by this authorized Stage B1 implementation. The assertion
lives inside a **frozen Stage A artefact**, which this grant forbids altering, so it was left
untouched and is carried into the Stage A correction that the D1/D2 defects already require.

## 8a. CORRECTION 1 — applied, and this validation re-run against it

The owner's correction chain has been executed. **D1 and D2 are corrected, both interim
normalisations are removed, Stage A was re-frozen (#2, with #1 retained) and re-reviewed
(`STAGE A ACCEPTED`), and this B1 validation was re-run against the corrected construction.**

The re-validation now reports **`ADMISSION_INCOMPLETE` with no integrity failures** — the
construction defect is gone. H2, H3 and H4 pass; H1's false-admission component passes with zero
false admissions; and H1's true-admission threshold is reported as not evaluable at the
validation population's size of two, because the Wilson lower bound of 0.90 needs at least
n = 35 while the synthetic population has 2. The frozen construction's measured impact is
**0 / 2,992** candidates affected by D1 and **0 / 206** units affected by D2, with the 203
deliberately forged-origin fixtures counted separately.

**The B1 freeze checker's readiness dimension is now derived from the measured impact** rather
than hardcoded, so a stale readiness claim is impossible. It reports
`READY_FOR_A_STAGE_B2_AUTHORIZATION`, which describes **the fitness of the frozen construction
only**: a Stage B2 execution authorization is still required, and readiness is not permission.

## 9. Final status

| | |
|---|---|
| **B1 implementation** | **COMPLETE** — 21/21 B1 tests pass; the validation run completed; the refusal battery is 6/6; the freeze check passes over 19 artefacts |
| **B1 frozen** | **YES** — `results/slic_r5_stage_b1_freeze/FREEZE_MANIFEST.json` |
| **B2 execution** | **UNAUTHORIZED AND BLOCKED** — the request is unsigned, unflagged and its placeholders unresolved; and the Stage A construction is defective, so `slic_r5_b1_freeze_check.py --check --require-b2-ready` returns `REFUSED stage_b2_not_ready` |
| Experimental measurement | **none** — no closure computed for the 206-unit population, no admission decision made on it |
| Labels · production inference · semantics | not authorized, not used |
| R1–R4 and their evidence | untouched; all freeze checks pass |

**B1 completion does not authorize Stage B2 execution.** The recommended sequence is: a Stage A
correction of the two construction defects → a new Stage A freeze → a fresh owner authorization
bound to the corrected digests → a B1 re-validation against the corrected construction (with the
interim normalisations removed) → and only then a Stage B2 execution authorization.
