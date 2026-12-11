# NEXT-1 — Independent Review Checklist

**For a reviewer other than the protocol's author.** Reviewing this checklist
does **not** authorize execution. A completed review is an input to the
execution gate (§14 of the preregistration); the gate has several further
requirements, and **none of them is satisfied by this review.**

**Object under review:** `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md`
(protocol digest: the sha256 in `authorization/ungranted/sir_next1_preregistration_manifest.json`).

**Reviewer:** ______________  **Date:** __________  **Protocol digest reviewed:** __________________

---

## A. The question and its provenance

- [ ] **A1.** The central question is stated as one question and is the question SiR-ICE could not answer.
- [ ] **A2.** Every statement about SiR-ICE's results matches the shared derived source (`results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json`), including the interaction's Holm-adjusted p and the seeds-above-baseline counts.
- [ ] **A3.** The historical boundary is stated: **no backend identity exists for the 240 executed units**, and the campaign-wide acceleration benefit is not demonstrable from them.
- [ ] **A4.** Nothing in the protocol reinterprets, reopens or amends SiR-ICE, its results, or its acceptance criteria.

## B. Requirements F1–F7

- [ ] **B1.** F1–F6 preserve the original specification's intent exactly (`docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md` §2). Any change of intent is flagged as a defect, not accepted silently.
- [ ] **B2.** Each requirement names its implementation target, its acceptance criterion, its evidence artefact and its **fail-closed** behaviour.
- [ ] **B3.** F7's acceptance criterion requires **actual** backend identity from the implementation, **not** a configuration declaration.
- [ ] **B4.** F7 binds the identity to the artefact (receipt digest) and to the record's own digest, so a post-hoc edit is detectable.
- [ ] **B5.** **No retrospective backend identities are invented for the historical 240 units.**
- [ ] **B6.** Every requirement that touches a bound file is identified as such, and the digest consequence is stated.

## C. Equivalence contracts and instrumentation that can fail

- [ ] **C1.** **E1 (exact/bitwise) for the Icarus and E2 (behavioural + parameter hash) for the ALS are preserved as distinct contracts**, and a record carries which one applied.
- [ ] **C2.** Timing similarity, structural similarity and approximate agreement are **not** accepted as equivalence evidence anywhere in the protocol.
- [ ] **C3.** The mutation-proof requirement is present, and the baseline of **11/11 detected on 1,863 checks** is cited as the floor to meet or exceed.
- [ ] **C4.** The **silent wrong-answer** failure (the binary-search key built from the nonzero count rather than the column count) is carried forward as a requirement on the instrumentation, not as a historical anecdote.
- [ ] **C5.** The **combined-tree** equivalence re-proof is required before any NEXT-1 unit runs, because a proof of a tree that is not the adopted tree certifies nothing.
- [ ] **C6.** The vacuous-proof failure mode (every arm running the reference) is prevented by the path gate, and the review confirms the gate's refusal behaviour is required.

## D. Design and measurement

- [ ] **D1.** The four learning cells are inherited unchanged, and everything inherited from SiR-ICE (sequences, split, episodes, probe trials, G = 15, checkpoints, exposure ledger, task stream) is stated.
- [ ] **D2.** The ten cell-conditions, their interventions and what each decides are explicit, including the **C1 dissociation floor**.
- [ ] **D3.** Independent variables, dependent measurements and the held-fixed quantities are tabulated.
- [ ] **D4.** Every derived measurement has its raw evidence required in the envelope, and "a derived endpoint with no raw rows is not evidence" is stated.
- [ ] **D5.** Substrate participation requirements are per substrate and per unit, and the ALS is described as a **hybrid GNN + state-space-model** substrate (not spiking) while the Icarus is the spiking substrate.
- [ ] **D6.** `ds007739` is nowhere described as an integrated substrate.

## E. Sample size, order and analysis

- [ ] **E1.** The seed count of 24 is justified from the power analysis, and the review confirms the DP exact test is proved equal to the reference enumeration.
- [ ] **E2.** The unit budget (624) and the seed/restart pairing of every arm are stated, and the review confirms the arms are matched to the same seed **and restart**.
- [ ] **E3.** Randomization and counterbalancing are specified (Latin-square order within seed blocks, published permutation, recorded per unit), and the review confirms no analytic flexibility is created by them.
- [ ] **E4.** The analysis is performed **once**, on the complete matrix, with no interim analysis and no optional stopping.
- [ ] **E5.** Family A (5 contrasts) and Family B (9 arm contrasts) are Holm-corrected separately, and the capability rule is stated as a **ratio** (≥ 5/6 of seeds), preserving the inherited ≥ 10/12 rule without ceiling inflation.
- [ ] **E6.** The control-compliance criterion is a magnitude criterion with a stated point threshold and a stated CI bound, and the reviewer has explicitly ruled on **D2** (the +0.25 CI bound is new).
- [ ] **E7.** The reachable-block treatment of `pristine_restore` is inherited and explicitly **not** a null result.
- [ ] **E8.** Every contrast is reported with the same completeness whether it passes or fails.

## F. Validity, exclusion and incidents

- [ ] **F1.** Unit validity requirements are enumerated and checkable, and invalid units are recorded rather than repaired.
- [ ] **F2.** The experiment-level acceptance criteria A1–A7 are complete, and the review confirms that **an instrument failure (A1, A5, A6, A7) prevents the scientific criteria from being evaluated at all.**
- [ ] **F3.** Stopping conditions are explicit and include the F7 identity failure and a mutation proof that fails to detect.
- [ ] **F4.** Incident handling follows the SiR-ICE quarantine pattern, and a corrective repeat is a **separate authorization**, never folded into the original run.
- [ ] **F5.** Imputation is prohibited; replacement runs require separate authorization.
- [ ] **F6.** The negative/inconclusive/failed-result decision table is frozen before execution, and the "control non-compliance" row forbids **any** attribution claim.

## G. Reproducibility and the gate

- [ ] **G1.** The protocol digest, the package digest and the implementation commits are named as gate items.
- [ ] **G2.** The pre-execution integrity checks include the combined-tree equivalence re-proof, the exact-test equality proof, the doubles proof for F1–F7, the mutation suite, and the empty NEXT-1 result root.
- [ ] **G3.** The scope of a future execution authorization is exact: the 624 units, the seeds, the restarts, the result root, and the recomputed scope ceiling. **The exhausted SiR-ICE scope is not reopened.**
- [ ] **G4.** Every unresolved decision (D1–D7) is listed with its owner, and the reviewer confirms none of them can be settled by the agent without a decision.

## H. Boundaries

- [ ] **H1.** The protocol states what it cannot establish: general reasoning, general/episodic memory, a validated trust policy, mid-episode recovery, behaviour beyond the characterised regime, and Level 2.
- [ ] **H2.** **No execution is authorized by this document, its approval, the implementation's completion, or this review.**
- [ ] **H3.** The three workstreams remain separated: no acceleration result is used as capability evidence, and the fundraising narrative is not used as scientific evidence.

---

## Reviewer's findings

| # | Finding | Severity | Required change |
|---|---|---|---|
| 1 | | | |
| 2 | | | |

**Reviewer verdict:** ☐ **approved for submission to the execution gate** ☐ **approved with the findings above incorporated as a documented amendment** ☐ **returned for revision**

**Reviewer's signature:** ______________  **Date:** __________

**Reminder:** approving this protocol does **not** authorize an experimental unit to run. Execution requires the separate authorization described in §14.1, including the rebuilt package digest, the protocol digest and the unit count.
