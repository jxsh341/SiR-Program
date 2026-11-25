# SLIC-R5 — consolidated review of the three corrections

> **VERDICT: ALL THREE CORRECTIONS VERIFIED.** Review only: it authorizes nothing and recomputes no
> experimental result. **The first B2 execution's verdict remains `ADMISSION_UNSAFE` with its frozen
> evidence, and it was not re-scored.**

**Review artefact:** `results/slic_r5_corrected_review/CORRECTED_REVIEW.json` ·
re-runnable with `python scripts/slic_r5_corrected_review.py`.

---

## 1. Correction 1 — the corrected ground-truth construction (Stage A)

| requirement | result |
|---|---|
| each expected decision derived from the **actual frozen criteria**, not from class membership | **PASS** — the derivation applies the four preregistered criteria to the construction's own facts and does **not** call the gates |
| the old and corrected labels recorded, with a reason for every changed decision | **PASS** — every candidate retains `previous_class_based_label`, `expected_decision`, `expected_refusing_gate`, `expected_decision_reason` and `label_changed` |
| the original Stage A construction and all B2 evidence preserved | **PASS** — Stage A freezes #1 and #2 retained; the B2 evidence freeze intact |
| independent agreement demonstrated before the new freeze | **PASS** — **2,992 / 2,992 candidates**, **0 disagreements** with an independently written re-derivation (`slic_r5_ground_truth.derive_from_criteria`) |

**51 labels changed**, exactly as the diagnosis predicted: **26 A9** (the premise is the unit's own
withheld fact and its predicate *survives* in the target because another withheld fact shares it,
so the frozen criterion admits it) and **25 T1** (the withdrawn fact's predicate cannot participate
in any rule, so the criterion correctly refuses it).

**The construction diagnosis — recorded as a diagnosis, not a re-scoring:** the corrected labels
agree with the mechanism's recorded decisions on **8,970 / 8,970 = 100.00%** across the three
frozen runs. **No endpoint, verdict or analysis of the first execution was recomputed**; the B2
evidence freeze's checker still asserts the recorded verdict, the endpoint statuses and every zero
count, and the review verifies that no run's analysis carries the revised H2.

## 2. Correction 2 — H2-REVISION-1 (preregistered endpoint change)

| requirement | result |
|---|---|
| a revised protocol with an explicit rationale | **PASS** — `slic_r5_protocol.py` and `results/slic_r5_protocol/` revised; the original H2 text is retained inside the artefact with a `revision` block naming what it supersedes, the inconsistency it exposes, the owner's decision and the rationale |
| eligibility determined from the frozen admission criteria **independently of the recovery results** | **PASS** — a unit is eligible only if **every** one of its withheld premises (its T1 candidates) was **admitted**; the analyser computes this from the run's admission arm alone |
| the primary denominator restricted to fully admissible units, with whole-closure equivalence still required | **PASS** — whole-closure equivalence, the stronger test, is retained for the eligible units |
| excluded units, their refusal reasons, and the all-population closure difference reported separately | **PASS** — the analyser reports `excluded_units` with each unit's refusal reasons, and `closure_equivalence_over_all_population` |
| the original H2 not silently altered | **PASS** — the revision is a marked section in `docs/SLIC_R5_PROPOSAL.md` (§7a) and a `revision` block in the preregistration; the superseded text is preserved |
| the first B2 result not rewritten | **PASS** — the recorded verdict and evidence are untouched |

**The change resolves a logical contradiction between two preregistered criteria; it does not relax
a criterion to accommodate a result.** Comparing only derived literals was considered and rejected
— it could conceal missing premise recovery.

## 3. Correction 3 — the proof-step criterion (B1)

| requirement | result |
|---|---|
| ground-fact recovery accepts a valid zero-step proof | **PASS** — the admitted premises and the retained facts are ground facts and need no inference step; the independent closure verification and the admission and provenance evidence remain mandatory |
| derived-literal recovery requires a verifiable derivation | **PASS** — every closure literal that is not a ground fact must appear as the **head** of a proof step, i.e. have a verifiable derivation from the admitted premises and the registered rules |
| a zero-step ground fact never confused with an unsupported assertion | **PASS** — the two components are recorded separately (`ground_fact_recovery`, `derived_literal_recovery`), and a recovery is claimed only when **both** hold |
| a new B1 freeze; the old freezes retained | **PASS** — B1 freeze #4 issued; #1, #2 and #3 retained |

The B1 validation was re-run: refusal battery **6/6**, verdict `ADMISSION_INCOMPLETE`, **no
evidence-integrity failures**, and the fixtures now demonstrate both recovery components.

## 4. The bindings and the frozen artefacts

| freeze | artefacts | status |
|---|---:|---|
| Stage A freeze **#3** | 14 | byte-identical |
| R5 proposal/protocol freeze **#2** | 8 | byte-identical |
| B1 freeze **#4** | 19 | byte-identical |
| B2 evidence freeze (first execution) | 34 | evidence byte-identical; the instrument artefacts are verified against the **historical** authorization record, and the divergence is **reported**, not hidden |

**All six superseded freezes are retained** as historical records: Stage A #1 and #2, the proposal
#1, and B1 #1, #2 and #3.

**The divergence is explicit.** The first execution's instrument, its Stage A and B1 freeze
manifests and its B1 authorization have all moved on under the owner's three authorized
corrections. The B2 freeze therefore preserves
`results/slic_r5_b2_freeze/STAGE_B2_AUTHORIZATION_AS_EXECUTED.json` — the authorization **as it was
when the experiment ran** — and the checker verifies the executed instrument against that record
while printing the current live digests, so the difference between what produced the evidence and
what is now on disk can never be mistaken for the evidence having changed.

## 5. What is required next

A **fresh, explicit Stage B2 execution authorization** bound to the corrected digests — the Stage A
construction with the corrected labels, the revised protocol with H2-REVISION-1, and the corrected
executor and analyser — verified against the live files immediately before execution, and then the
three independent runs.

**The previous B2 grant does not carry forward.** No production change is authorized, and no
successor experiment is authorized.
