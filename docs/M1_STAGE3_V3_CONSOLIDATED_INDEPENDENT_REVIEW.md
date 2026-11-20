# Consolidated Independent Review — SiR M1 Stage 3 v3 Candidate Package

**Scope:** one integrated review of the R2 findings, journal schema, actual implementation,
experimental design, and preservation/governance, per the agreed consolidation. **Read-only:
no source, evidence, or authorization file modified.** All hashes recomputed by the reviewer;
all tests re-run by the reviewer.

## Independently recomputed facts

- Runner `src/m1/stage3_matrix_v2.py` = `a232bff0cca2926e29199f354c7128478d2f667cd99078e6ca885a2e43a74606` ✓
- `src/m1/scenario.py` = `b210eb4f45475d0f40bfd527a7a1c0124cfaef74c26dd8ea201173d30c33b0fc` ✓ (full hash)
- `src/m1/attempt_ledger.py` = `65c8c9d5…` (unchanged since the validated R1 review) ✓
- Tests re-run: 18/18 new (ledger-integrity + instrumentation) pass; **full suite 251 passed,
  5 skipped (exit 0)**. No test engages the spike guard or real substrates.
- v1 + frozen-v2 manifest pinned files: **0 mismatches**; crashed v2 `execution/` byte-identical
  to `audit/v2_execution_manifest.json`; authorization records present and well-formed
  (gate2 2026-11-12, gate2_v2 2026-11-13 binding runner `78b3faa1…`, r1_source_modification,
  v3_preparation).

## Verdicts by area

1. **R2 findings — PASS.** Every load-bearing claim re-verified in source: `known_grid()` hides
   undiscovered obstacles (`environment.py:362-368`); `_move` into the cell returns BLOCKED
   (`:281`); the only replan trigger is execution-time BLOCKED → `replans += 1` +
   `reveal_blocked` (`coordinator.py:485-495`); `_plan_stale` considers only goal/resource
   changes (`:420-436`); v2's `plan_changed` is captured only in the perturbation branch of
   `_run_episode`; v2 obstacle summaries (`replans=0`, `plan_changed=false`, `obj=true` ×5)
   re-read from the immutable ledger. The H-C2b/H-C2c non-distinguishability (C3) is correctly
   preserved. v2 conclusions (B FAIL, C FAIL) are not altered anywhere.
2. **Journal schema — PASS WITH CONDITIONS (V3-C1).** The schema is complete and testable as a
   *contract*, and the persistence plumbing + 4 implemented invariants are tested. However, of
   the required kinds, the coordinator currently emits `perception`, `retrieval`,
   `icarus_retrieval`, `plan`, `action_result`, `evaluation`, `learning`, `stop_and_report`,
   `obstacle_injected`, `perturbation` — but **not yet** `action_selected` (with reason),
   `replan` (with prev/new plan hashes), or `state_belief`. Condition V3-C1: implement these
   three kinds (and `plan_hash` on `plan` entries) in the coordinator **before the v3 freeze**,
   with tests, so the schema's "required" list matches emitted reality.
3. **Actual implementation — PASS.** All instrumentation sites verified in code
   (`plan_at_injection`/`plan_after_injection` at `:593/:803`, `journal_entries` propagation
   and `_consistency_checks_v3` at `:741/:791/:806`, `rc2.update(child)` at `:863`,
   `route=[...]` in `scenario.py:29`); 18/18 targeted tests pass, including chain-verified full
   journals, injection-route recording, and the E-gate child record. Governance property
   re-verified: `run_matrix_v2` binds the runtime runner hash into `verify_authorization`
   before lock/substrate import, so the v3-candidate runner (`a232bff0…`) **cannot** execute
   v2 under the old authorization (still pinned to `78b3faa1…`) — rc 3, nothing acquired.
4. **Experimental design — PASS.** The 29 carried units match the audit's never-begun list
   exactly (resume-twin ×4 + restart ×5 + e2e ×5 + 3 comparison arms ×5; v3 re-runs all 5
   resume-twins behind the gate). Statistics carried over unchanged (CP per criterion, no
   pooling, missing = failed, denominators 5 seeds/condition, guard absolute). A/D exclusion
   rule present and currently false (acquisition/outcome/classify paths unmodified). B/C
   re-probes correctly conditional on a preregisterable change.
5. **Evidence preservation and governance — PASS.** Hashes above; v1/v2/crashed-execution
   immutability verified; authorization records enforce the sequence; halt rule intact
   (R1 validated; freeze + execution still gated).

## E-gate verdict (explicitly requested): **SAFE — it cannot convert missing evidence into a pass**

Frozen criterion E requires "5/5 resumed runs match their twin …". An EXCLUDED twin never
counts toward the numerator; under the frozen missing-data rule, missing artefact = failed
condition, exclusions are reported separately with reason, and denominators are never replaced.
Therefore the gate can only yield FAIL or NOT EVALUATED for the resume component — never a
pass — and the exclusion path is now schema-valid and audited (R1). Verified against the
preregistration text and the ledger semantics.

## Overall verdict: **PASS WITH CONDITIONS**

Single blocking-free condition: **V3-C1** (emit `action_selected`, `replan`, `state_belief`
kinds + `plan_hash` per the schema, with tests, before freeze). Everything else passes as
verified above. **This review authorizes neither freeze nor execution.** Sequence after this
review: address V3-C1 → consolidated package freeze → explicit human authorization binding the
final runner/protocol/seed-manifest hashes → v3 execution. M1 remains NOT QUALIFIED; SiR remains
Level 1 — Experimental Integration.
