# SiR M1 Stage 3 v3 — Experimental Package Plan (DRAFT — NOT FROZEN, NOT AUTHORIZED FOR EXECUTION)

**Status:** preparation-phase draft under `authorization/v3_preparation_2026-11-14.json`.
Freeze requires the consolidated independent review + explicit human authorization binding the
new runner / preregistration / seed-manifest hashes.

## 1. Evidence layers (unchanged discipline)

v1 (failed, historical) · v2 (crashed at 64/93, permanently closed, immutable) · v3 (this
package). v2 conclusions stand: A PASS, D PASS, B FAIL, C FAIL, E/E2E NOT EVALUATED, M1 NOT
QUALIFIED. v3 does not reinterpret v2.

## 2. Unit scope

- **Carried forward (29 unexecuted v2 units):** resume-twin ×5, restart-from-scratch ×5,
  e2e ×5, e2e-als-only ×5, e2e-icarus-only ×5, e2e-stateless ×5 — with E behind the feasibility
  gate (below) and full sub-flag recording per twin.
- **Conditional B/C re-probes (≤5 each):** included ONLY if the R2 investigation produces a
  defensible, preregisterable change (e.g., corrected replan accounting, plan-at-injection
  verification). Any environment/protocol change is a NEW preregistered element, never a v2
  retrofit.
- **A/D: excluded** unless the R1/v3-instrumentation diff provably touches their execution paths
  (rule from the R1 review; currently false — acquisition/outcome/classify functions unmodified).
  If triggered, re-run A/D controls at frozen denominators (8 acquisitions, 5 seeds).

## 3. Instrumentation now in the v3-candidate runner (validated by tests)

- Full coordinator journal persisted per attempt (`journal_entries` → `subsystem_journal`).
- `consistency_checks` per attempt (chain, plan-entries-cover-replans, injection recorded,
  plan-at-injection captured).
- `plan_at_injection` / `plan_after_injection` and `route` on `obstacle_injected` (C2).
- Resume-twin child record stores full sub-flags (E gate).
- R1 ledger integrity (validated): transactional appends, quarantine, EXCLUDED routing, rc 7.
- Tests: 12 ledger-integrity + 6 instrumentation = 18/18 pass; full suite **251 passed, 5
  skipped** (256 collected), exit 0. No test engages the spike guard or real substrates.

## 4. Statistics and acceptance (carried over unchanged)

Frozen per-criterion acceptance strings; Clopper–Pearson exact CIs per criterion, no pooling;
denominators 5 env seeds/condition, 8 acquisitions only where A/D paths are touched; guard
events = absolute FAIL with spike counts; missing artefact = failed, never imputed; exclusions
documented with reason, never replaced; coordinator-only success never counted as subsystem
contribution; claim boundaries per criterion preserved.

## 5. E feasibility gate (must pass before the twin pairs are committed)

Run the resume feasibility check with full sub-flag recording (reference-level first, then one
real-substrate probe under a separate mini-authorization if needed). If `recovery_established`
cannot be true under the F6 limitation, resume-twin units are EXCLUDED with reason and E's
resume criterion is re-scoped to coordinator/environment continuity in the v3 preregistration.
Never forced to pass.

## 6. Governance sequence for v3

1. This package + the v3-candidate runner (instrumented) → **one consolidated independent review**
   (the single major review, per the new working approach; safety-critical intermediates only).
2. Review PASS → freeze v3 preregistration + seed manifest + manifest (hash-pinned).
3. Explicit human authorization record binding runner/protocol/seed-manifest hashes + v3 outdir.
4. Only then: execution. Any failure → frozen decision tree (implementation vs scientific), no
   re-run under the same authorization.
5. Post-execution: WP7-style audit on v3 outputs only; v1/v2 evidence stays immutable.

## 7. Objective

A scientifically defensible SiR M1 determination — not merely another completed experiment.
Current maturity: **Level 1 — Experimental Integration; Level 2 not achieved.** No AGI/frontier
claims at any point.
