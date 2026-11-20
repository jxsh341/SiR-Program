# R3 — Recovery Experiment Proposal (SiR M1 Stage 3 "v3"; design document only)

**Status:** proposal for independent review. **Not preregistered, not frozen, not authorized, and
no execution is implied.** The crashed v2 execution remains immutable historical evidence and is
never resumed.

## 1. Principles

1. Separate evidence layers: v1 (failed, historical) / v2 (crashed at 64/93, immutable) / v3
   (new, separately preregistered and authorized).
2. A corrected runner (R1) never changes scientific verdicts: B and C stay FAIL until R2 +
   new evidence say otherwise.
3. Smallest defensible scope: cover exactly the NOT EVALUATED evidence (E, E2E) plus targeted
   B/C re-probes **only if** R2 shows a fixable, preregisterable cause. Do not re-run A/D unless
   the R1 diff provably touches their code paths (prove by diff + tests); if it does, include
   their controls at the same denominators (8 acquisitions, 5 seeds).
4. Missing artefact = failed condition; no imputation, no replacement reps; exclusions
   documented with reason (validly emitted post-R1).

## 2. Proposed v3 unit scope

| Block | Units | Rationale |
|---|---|---|
| E — resume-twin | 5 twin pairs | feasibility-gated (below) |
| E — restart-from-scratch | 5 | control for resume value |
| E2E | e2e ×5 + e2e-als-only ×5 + e2e-icarus-only ×5 + e2e-stateless ×5 | the 20 unexecuted integrated/comparison units |
| C re-probe | 5 | only if R2 identifies a preregisterable placement/trigger fix (e.g., obstacle placement verified against the planned route) |
| B re-probe | 5 | only if R2 identifies a preregisterable perturbation-delivery fix |
| A/D | 0 (unless R1 diff touches their paths → then their controls at frozen denominators) | already PASS within claim boundaries |

## 3. Feasibility gate for E (before committing the twin pairs)

Run a **non-experimental, read-only/design-level** check first: under the F6 limitation (no
mid-episode neural-sim recovery; claim boundary = coordinator/environment continuity), can
`recovery_established` ever be true for a killed-then-resumed coordinator/environment pair? If
no, E's resume criterion is untestable by design: emit EXCLUDED-with-reason (validly, post-R1)
for all twins and record E as NOT EVALUATED with documented cause — never force a pass. If yes,
proceed with the 5 twin pairs at frozen denominators (identical final state_hash, 0 repeated
completed actions).

## 4. Governance chain (all required, in order)

1. R1 remediation implemented → new runner SHA256.
2. R2 investigation report accepted (B/C classification + any v3 design changes).
3. v3 preregistration written and frozen: `preregistration_v3.json` (criteria semantics
   unchanged in kind; any environment change explicitly preregistered), new seed manifest
   (seed-disjoint from v2 wherever units are re-run), `FROZEN_PROTOCOL_MANIFEST.json` pinning all
   four files by SHA256.
4. Independent review of the v3 package + remediated runner (same 10 objectives as the Gate 2
   v2 final review: F1–F8-style checks, lock/ledger/journal integrity, 150k guard absolute,
   provenance, v1/v2 immutability).
5. WP7-style post-execution analysis framework updated for v3 (PASS/FAIL/INCONCLUSIVE/NOT
   EVALUATED, CP intervals per criterion, no pooling).
6. **Human authorization** record binding runner + protocol + seed-manifest hashes and the v3
   outdir; execution only then.

## 5. Statistics and interpretation (carried over unchanged)

Clopper–Pearson exact CIs per criterion, no pooling; denominators 5 seeds/condition, 8 acquisitions
only where A/D paths are touched; guard events = absolute FAIL with spike counts; coordinator-only
success never counted as subsystem contribution; claim boundaries per criterion preserved.

## 6. Non-goals and boundaries

No M1 qualification claim, no Level 2, no AGI/frontier/superiority claim regardless of outcome;
maturity stays Level 1 until evidence says otherwise. Even a full v3 pass establishes only the
capabilities the v3 criteria actually test. v1/v2 packages, the crashed execution, and audit
artefacts remain byte-immutable throughout.
