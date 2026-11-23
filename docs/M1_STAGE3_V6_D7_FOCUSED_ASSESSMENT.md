# D7 — Final focused independent assessment of SiR V6

## 1. Assessment identity

| | |
|---|---|
| Authoritative manifest | `0f0943d1564e50c9e62cb147a2fe2415e6d4568a14dc9eed9ef6e99976531b53` |
| Manifest recomputed from disk | identical, on the raw bytes |
| Repository HEAD | `993e1545e2a3ba9d4b813084aeda9a4668b56337` |
| Manifest's own `git_commit` | `c4a3de6c423aaa2a9c123db373f900949919fd79` (the binding commit; the two later commits are the freeze and the documentation) |
| Assessment date | 2026-11-22 (UTC) |
| Mode | read-only; all probes live in the Hermes scratch directory, none in the repository |

The assessed package is the twelfth manifest itself, not a description of it: the file's own
sha256 was recomputed and compared to the supplied value before anything else was assessed.

## 2. Package integrity

Recomputed independently; `freeze-check` was not used as evidence, only as a final consistency cross-check.

- **Manifest hash** matches the supplied twelfth manifest exactly.
- **42/42 pinned artefacts match on raw bytes.** No missing file, no mismatch, and none required CRLF normalisation.
- **Substrate commit** `5a82c8f37f4119c20365cad58fe0b1e37e805479` exists in the substrate repository (`fly-cognition`), **is that repository's current HEAD**, and its working tree is clean. All four pinned substrate files (`fly/__init__.py`, `fly/api.py`, `fly/plasticity.py`, `fly/training.py`) recompute to their pinned hashes.
- **Checkpoint** `checkpoint.pt` recomputes to `75942ba1f6805375…` (547,637 bytes), matching the frozen identity.
- **Internal consistency:** the manifest's `preregistration_sha256`, `seed_manifest_sha256` and `validation_report_sha256` match both the files on disk and the corresponding entries in its own pin table. `gates_status: ALL_V6_GATES_PASS` agrees with the gate results (8/8: V6-G1…V6-G8). All ten preconditions carry `ok: true`. The frozen report's five mutation claims equal the counts in the pinned reports themselves, and `open_findings_blocking_execution` is empty.
- **The protocol identity's source is frozen:** `results/m1_stage3_v51/gates.json`, from which the G3 selection is read, is pinned in the V6 manifest *and* in the V5.1 manifest (94 pins), and its current hash matches.
- **Unauthorised and unexecuted:** `execution_authorized: false`, no execution directory, no V6 authorization record, safeguard ledger PASS with 13 authorization records and none added.

One apparent failure during this area was my own probe's fault: it looked for a `passed` key where the manifest uses `ok`. All ten preconditions pass. No package defect was found.

## 3. I6 — independent read-back binding: **satisfied**

The chain was traced in code and then exercised on the real check function with synthetic artefacts.

1. **Protocol identity from the pinned record.** `scripts/v6_execute.py` calls `load_g3_readback()` and refuses before executing if it is unresolvable or carries no canonical identity. `src/m1/v6_analysis.py::_protocol_readback_identity()` resolves it again, separately, and likewise refuses.
2. **Executor measures the adapter it used.** `scripts/v6_executor.py` reads `getattr(als, "readback", None)` — the object `NativeALSWorkingMemory.decode_state` passes to `ridge_decode` — and computes `canonical_readback_identity()` over it, recording the candidate/config/delay/threshold alongside.
3. **Independent origins, stated precisely.** The two operands are produced by different operations on different objects: a live adapter attribute versus a fresh read of the frozen record. This is not the F-AN-2 tautology (`sender_id == receiver_id`, both assigned from one variable). It is, however, a **consistency binding between the executed read-back and the frozen record**, not an independent confirmation of the record's correctness — see §7.
4. **Missing identities refuse** (no protocol identity; no measured identity; no `readback_identity` block at all).
5. **Mismatched identities refuse**, including the decisive case where the hand-off's own two fields agree with each other: the structural sub-check alone would have passed that artefact, and it no longer decides the outcome.
6. **The analysis independently resolves the protocol identity** and never reads it from the unit records.
7. **Every read-back unit must match it**, by name and per replicate.
8. **One identity per set** is enforced: `if identities != {protocol_identity}` refuses a set decoded with two decoders, or with none that is the protocol's.
9. **Recorded parameters agree with the preregistration**: candidate, config, delay and threshold are compared against `prereg["frozen_readback"]` for every read-back unit. On the real adapter these are C5 / CFG-TRAINED / 6 / 0.0, matching the preregistration exactly.
10. **`blanked` is correctly bound, not exempted.** `NO_READBACK_ARMS == ("no-als",)`. A `blanked` unit with no identity **refuses**, with the protocol identity passes, and with a forged identity refuses. The no-ALS arm passes only with `NO_READ_BACK` on both sides of the hand-off and refuses if it acquires an identity or if its hand-off says otherwise.

**Non-vacuity demonstrated, not asserted.** Substituting the adapter's read-back (one decoder weight changed by 0.5, threshold 0.9) yields identity `803a7923…` instead of `08a9d2a7…`, and I6 refuses that unit.

## 4. I7 — independent plan-hash provenance: **satisfied**

- **The gate certifies the plan hash.** `gate_v6_g2_plan_single_sourced` validates the preregistered plan through `V6Plan`, takes `v6plan.plan_sha256` as its `state_sha256`, and refuses if the preregistration records a different hash for its own plan.
- **The caller obtains it from the frozen gate record**, `results/m1_stage3_v6/validation_report.json`, selecting V6-G2's `state_sha256`, and **refuses before executing** if it cannot be read or is empty.
- **The executor cannot substitute its own value.** `gate_plan_sha256` occurs only as a parameter and as the stored artefact field; there is no assignment from any plan object. (An apparent failure here was my probe counting string occurrences: the token appears twice on the storage line, as key and as value.)
- **Missing hashes refuse**, on either side, on the real check function.
- **A gate that certified a different plan refuses**: rebuilding the plan with `interrupt_after: 99` produces a different hash and I7 fails with "the gate certifies a configuration the experiment never runs".
- **The two sides agree on the real plan**: the frozen gate record's V6-G2 hash is `c265546f68e1df3b…`, identical to `V6Plan.from_dict(prereg["plan"]).plan_sha256` recomputed here.
- **The analysis's preregistration binding** is present and separate from the executor: it validates the plan and its hash against the preregistration rather than trusting the unit records.

## 5. Analysis and test integrity

- **Refusal tests re-run independently:** the eight synthetic read-back/identity/frozen-read-back tests in `tests/test_m1_v6_analysis.py` pass. They fabricate unit records; no substrate is loaded and no protocol unit is executed. The contract checks were exercised directly on synthetic artefacts (§3, §4) rather than by re-running the unit-executing contract fixtures, which this assessment's no-execution boundary excludes.
- **Mutation evidence verified by provenance, not by repetition.** For each of the five suites, the report's `script_sha256`, `module_sha256` and `tests_sha256` recompute to the current files; the number of mutants each script **defines** (counted by parsing its AST, not by importing or running it) equals the number killed and the number of passing controls; every mutant's target test exists in the pinned test file; every per-mutant record shows `killed: true` with `control_passed: true`. Totals: **10/10, 11/11, 25/25, 17/17, 74/74** — 137 mutants, 137 controls.
- **The seven new binding mutants** are present and killed against passing controls: three in the contract suite (another read-back accepted; missing protocol identity accepted; missing gate hash accepted) and four in the analysis suite (no identity accepted; another read-back accepted; a parameter contradicting the preregistration accepted; an identity on a no-read-back arm accepted).
- **Executability probe re-run: 12/12.** The critical question is answered affirmatively: **the real adapter produces exactly the expected canonical identity `08a9d2a70b2855dd…`**, while a different threshold and different cue prototypes each produce different identities, and no decoder yields `None` rather than "any". The checkpoint is loaded only to identify the adapter's read-back; no protocol unit is executed, no acquisition is run, no band seed is consumed, no execution directory is created.
- **Frozen validation report** carries the canonical identity, the projection, the independence argument and the probe result, and its mutation claims match the pinned reports.
- **Full test suite:** not re-run in this assessment. The binding-relevant logic was exercised directly instead, and re-running the unit-executing fixtures would have conflicted with the no-execution boundary. This is a scope choice, recorded as such, not a claim that the suite passes.

Two apparent failures in this area were my probe's limitations, resolved explicitly: `MUTANTS` is an annotated assignment, which my first AST walk missed; and one M1 mutant's `test` **label** reads `END_TO_END` where the real test is `END_to_END`. That test exists at `tests/test_m1_verifier_contract.py:117`, and the mutant's own `detail` records it failing — the kill evidence is intact.

## 6. Findings

**No new execution-blocking findings.** None of the closed findings (F-AM-1, F-AM-2, F-AN-1, F-AN-2, F-AN-3, F-AN-4) is contradicted by anything found here; they stay closed. F-AN-5 remains open exactly as scoped and is not a blocker: `run_gate` has no production caller, and the V5.1 raw-hash acceptance is correct by construction.

Two **non-blocking observations**, recorded for accuracy and requiring no correction before the authorization decision:

- **O1 — V6-G3 names the legacy identity, not the canonical one.** `gate_v6_g3_readback_resolves` sets its detail and `state_sha256` from `readback["decoder_sha256"]` (`0a8de691…`, the `selection_identity()` of the raw selection), while the execution record is bound to the canonical identity (`08a9d2a7…`). Nothing in the I6/I7 chain consumes V6-G3's state hash, so this cannot fail open: both values are pinned, both are sensitive to substitution, and the canonical identity is recorded in the frozen report's `readback_binding`. The only risk is reader confusion when comparing a gate detail with an execution record. The legacy and canonical projections differ solely in `cue_cells` (`None` in the raw selection versus the decoder's own cells), which was verified directly.
- **O2 — one cosmetic label mismatch** in `mutation_m1_contract.json` (the `END_TO_END` / `END_to_END` case difference above). The report's counts, provenance hashes and per-mutant `detail` are correct.

## 7. Limitations

- **Authorship is not independent.** This assessment was performed by the same agent that implemented the binding. The method was independent — every hash recomputed, the checks exercised adversarially on synthetic artefacts, provenance parsed rather than imported — and every probe is preserved and re-runnable, but it is not an organisational second opinion. If D7 requires independence of authorship rather than of method, that requirement is not met by this report.
- **What I6 cannot detect.** Because the adapter loads its read-back from `load_g3_readback()` by default, an edit to the pinned G3 record moves both operands together and I6 stays silent. That case is covered by the manifest pin, not by I6: a tampered copy of the record was shown to mismatch its pin and to yield a different protocol identity, under which a correctly decoded unit would be refused. The two mechanisms cover different cases and neither substitutes for the other; the freeze is therefore load-bearing for the binding, not incidental to it.
- **Not re-run:** the mutation suites and the full test suite (§5). Their evidence was verified by provenance and by direct exercise of the binding logic.
- **No scientific claim.** This assessment does not establish that V6's hypotheses are correct, that SiR has achieved Level 2, that the integrated system demonstrates general reasoning or general intelligence, or that the experimental outcome will support the intended cognitive claims. No experimental unit was executed and no result exists to assess.
- **D8 is untouched and remains the owner's separate decision.** This report changes no decision record, no manifest and no authorization state.

## 8. D7 verdict

**PASS**

The focused assessment establishes that the twelfth frozen package's relevant validation and binding requirements are satisfied: package integrity and provenance verify independently; the canonical identity covers the applied read-back content with no silent discard and no self-reference; I6 binds the executed read-back to the frozen record with two genuinely distinct operands and refuses on absence or mismatch, including on the `blanked` arm; I7's gate certification comes from the gate's own frozen result rather than the executor's self-report; and the supporting tests, mutants, controls and executability probe verify as relevant and current.

**No execution-blocking findings remain within the assessed scope.** F-AN-5 stays open as scoped and is not a blocker; O1 and O2 are non-blocking observations.

This verdict concerns the validation logic only. It is not an experimental result, not an execution, and not an authorization. D8 remains a separate decision for the owner.
