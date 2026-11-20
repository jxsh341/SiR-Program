# M1 Stage 3 Gate 2 v2 — Post-Execution Decision Tree (WP7)

**Status:** conditional, prepared before results exist. No outcome is assumed; no Level 2 claim is
made anywhere in this tree. Verdict inputs come from
`docs/M1_STAGE3_POST_EXECUTION_ANALYSIS_FRAMEWORK.md` (per-criterion PASS/FAIL/INCONCLUSIVE/NOT
EVALUATED under the frozen acceptance strings and failure-taxonomy precedence).

## 0. Two failure species — classify first

- **Implementation failure** — the runner/config/interface did not deliver the frozen protocol as
  intended (v1 precedent: RC1 empty `drive_body_ids` → 0.0 Hz; RC2 `present_cue` forbidden while the
  coordinator calls it every step; RC3 unmaterialized units). Signs: guard events from a wrong
  configuration, SafetyViolation at step 1, all substrate-wired units failing identically,
  EXCLUDED resume units from a broken restore path, missing families.
  → Fix the **runner/config**, never the protocol. Requires: fix → `py_compile` + full test suite →
  `preflight_v2` 28/28 → **new independent review** → **new human authorization** bound to the new
  runner sha256. The old authorization does not carry over.
- **Scientific failure** — the protocol ran as frozen and the capability was not shown (acceptance
  not met with discriminating controls, or a negative control passed ⇒ INCONCLUSIVE). The evidence
  stands; do not re-run, replace reps, or tune thresholds under this authorization
  (`execution_restrictions`). A new question needs a **new preregistered protocol version**.

## 1. Decision tree over criterion outcomes (A, B, C, D, E, E2E)

Let S = set of criteria with verdict PASS.

1. **Any GUARD_FIRED (absolute) in a unit feeding a criterion** → that criterion FAIL, regardless of
   other metrics. → Branch 4.
2. **All six = PASS** → Branch 2 (M1 Stage 3 real-substrate qualification supported, within each
   criterion's claim boundary). Level 2 still requires Branch 5 evidence.
3. **Mixed (some PASS, some FAIL/INCONCLUSIVE/NOT EVALUATED)** → Branch 3.
4. **FAIL dominated by an implementation signature (Section 0)** → Branch 4 (fix + re-review +
   re-authorize). If the failure is clean (protocol executed as frozen, controls discriminate) →
   scientific failure: record, do not re-run.
5. **Any criterion INCONCLUSIVE via CONTROL_NOT_DISCRIMINATING** → the mechanism is not
   established even if the positive arm passed. → Branch 3 (redesign the control in a new
   preregistered version; never re-score post hoc).
6. **Any criterion NOT EVALUATED (all its units EXCLUDED)** → report as not evaluated; check the
   exclusion reasons for an implementation fault (→ Branch 4) or an environmental one.

### Branch 2 — all criteria PASS (and E2E full-system advantage shown in ≥4/5 seeds)
- Record **Stage 3 M1 real-substrate qualification: QUALIFIED within the per-criterion claim
  boundaries** (A: characterized associative-memory regime only; B: coordinator attribution; C:
  planning in the seeded GridFetch family; D: acquisition-evidence + learning-disabled control;
  E: coordinator/env continuity only — no mid-episode neural recovery; E2E: integrated advantage
  over ALS-only/Icarus-only/stateless in this task).
- Explicitly record the precision boundary: threshold verdicts only (CP lower bounds 0.631 at n=8,
  0.478 at n=5 for perfect scores); no reliability claims.
- **This is not Level 2.** Go to Branch 5.

### Branch 3 — partial / inconclusive
- Claims are per-criterion only, inside each claim boundary. Identify which subsystem actually
  contributed (A needs a registered Icarus association + above-innate readout; D needs verified
  before/after change with the learning-disabled control clean; E2E needs the full system to beat
  all three arms).
- For each non-PASS criterion, state which of: acceptance not met / control non-discriminating /
  not evaluated, with the numbers and CIs.
- **When another experiment is warranted:** only for a *new* question, as a new preregistered
  protocol version with its own seed manifest, validation, independent review and separate human
  authorization. Never add conditions, replace or repeat units under the v2 authorization.

### Branch 4 — implementation failure detected
- Diagnose with the preserved evidence (attempt outcomes, `last_guard`, stderr of resume children,
  journal entries) — e.g. v1-style RC1/RC2/RC3 signatures.
- Fix runner/config only; frozen package, seeds, thresholds, acceptance criteria unchanged.
- Re-verify: `py_compile`, full test suite, `preflight_v2` 28/28, frozen hashes unchanged, v1
  untouched. New independent review of the new runner. **New authorization record** bound to the new
  runner sha256 + same frozen prereg/seed hashes. Only then execute.

### Branch 5 — what Level 2 (Unified Cognitive Prototype) still requires
Per `docs/M1_STAGE3_BASELINE_AUDIT.md` and the v1 completion report, NOT demonstrated even by a v2
full PASS: general reasoning; general/episodic memory (persistent memory beyond the coordinator
journal); replicated acquisition beyond the single characterized configuration; real-substrate A–E
*outside* the bounded claim regimes above; any integrated-system claim beyond the seeded
GridFetch/GNG521 regime. **Evidence needed before declaring Level 2:** new preregistered
experiments demonstrating those capabilities on real substrates, each independently reviewed and
separately authorized, plus the audit checklist green on each package. Until then: no Level 2
claim, no AGI/frontier-intelligence claim, and M1 acceptance ≠ Level 2.

## 2. Hard rules at every branch
- Guard is absolute; missing artefact = failed condition, never imputed; excluded reps never
  replaced; no pooling across criteria; separate CP CI per criterion.
- v1 evidence stays historical and separate; frozen v2 package and v1 package stay byte-identical.
- Authorization is per-runner-hash: any runner change voids it.
- Judge M1 against the preregistered acceptance criteria and controls — never against the count of
  successful units.
