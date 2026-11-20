# WP7 Completion Report — M1 Post-Execution Evidence Interpretation and Audit Framework

**Scope honored:** documentation and read-only inspection only. The frozen v2 protocol/manifest/
seed file/validation report, the v2 runner, and the ALS/Icarus repositories were **not modified**;
no experiment or acquisition was executed by this WP; **live execution outputs under
`results/m1_stage3_v2/execution/` were not inspected or altered while the run is underway** (only
the frozen package and prior docs were read); acceptance criteria and statistical thresholds were
not changed; no experimental outcome is assumed; **no claim is made that SiR has achieved M1 or
Level 2**.

## Deliverables

1. `docs/M1_STAGE3_POST_EXECUTION_ANALYSIS_FRAMEWORK.md` — per-criterion evaluation with the exact
   frozen acceptance strings (A–E, E2E), PASS/FAIL/INCONCLUSIVE/NOT EVALUATED definitions,
   negative-control interpretation, coordinator-only vs subsystem-contribution distinction,
   frozen statistical rules (Clopper-Pearson per criterion, no pooling, denominators, precision
   boundary, guard absolute, missing=failed, excluded-never-replaced).
2. `docs/M1_STAGE3_EVIDENCE_AUDIT_CHECKLIST.md` — read-only audit of all 93 units, attempt histories
   and dispositions, provenance/journal chains/hashes, seed assignments and adapter identities,
   guard events/exclusions/interruptions/recoveries, statistics vs the frozen plan, and package
   separation (v2 freeze, v1 immutability, substrate repos).
3. `docs/M1_STAGE3_POST_EXECUTION_DECISION_TREE.md` — next-step tree for every combination of
   criterion outcomes; scientific vs implementation failure; when a new experiment is warranted
   (new preregistered version + review + authorization); evidence required before any Level 2
   declaration.
4. `docs/WP7_COMPLETION_REPORT.md` — this file.

## Source documents consulted (all read-only)

- Frozen v2 package: `results/m1_stage3_v2/preregistration.json` (criteria, failure_taxonomy,
  statistics, end_to_end, execution_restrictions, substrate_baselines, environment_fingerprint,
  supersedes RC1–RC3, unit_families, guard), `seed_manifest.json` (independence_rules,
  allocations), `FROZEN_PROTOCOL_MANIFEST.json`, `validation_report.json`.
- Runner analysis code (read-only): `src/m1/stage3_matrix_v2.py` (`build_units_v2` :402-426,
  `classify_units`/`analyze_v2` :956-1035, execution machinery :1095-1222, CLI :1266-1293),
  `src/m1/stage3_matrix.py` (`clopper_pearson` :300-327, `verify_authorization` :190-247,
  `classify_exception` :364-370), `src/m1/attempt_ledger.py`, `src/m1/stage3_lock.py`,
  `src/m1/stage3_resume_v2.py`.
- Prior review/remediation docs: `docs/M1_STAGE3_GATE2_V2_INDEPENDENT_REVIEW.md`,
  `docs/M1_STAGE3_GATE2_V2_REMEDIATION_REPORT.md`,
  `docs/M1_STAGE3_GATE2_V2_FINAL_INDEPENDENT_REVIEW.md`.
- v1 historical evidence (read-only): `docs/M1_STAGE3_EXECUTION_COMPLETION_REPORT.md` (verdict
  NOT QUALIFIED; Level 2 not achieved; RC1/RC2/RC3 diagnosis), `docs/M1_STAGE3_BASELINE_AUDIT.md`
  (Level 2 "not demonstrated" list), `docs/M1_STAGE3_INDEPENDENT_REVIEW.md` (frozen CP widths).
- `sir-m1-stage3` skill (frozen analysis rules: guard⇒FAIL absolute; passing negative control⇒
  INCONCLUSIVE; missing artefact=failed, never imputed; incomplete reps excluded with reason; separate
  CI per criterion, no pooling; convention-vs-proven distinction).

## Unresolved ambiguities (flagged for the human at analysis time; not resolved here)

1. **NOT EVALUATED vs "missing artefact = failed condition".** The frozen statistics say a missing
   artefact is a failed condition and is never imputed; v1 used NOT EVALUATED for never-executed
   elements. For v2 the expectation is all 93 units execute, and EXCLUDED units are handled by the
   incomplete-reps rule (excluded with documented reason, no replacement). Interpretation adopted in
   the framework: a criterion with **zero executed units** is NOT EVALUATED; a unit-level missing
   artefact within an executed criterion fails that unit's condition. If the human reads the frozen
   rule as "any missing unit ⇒ criterion FAIL", the framework's NOT EVALUATED case collapses into
   FAIL — decide before looking at results.
2. **E2E "composite" metric.** The preregistration says the full system must beat ALS-only /
   Icarus-only / stateless "on the composite" in ≥4/5 seeds, but does not pin a single scalar
   composite formula; the runner scores E2E via the endpoint conjunction (`stage3_matrix_v2.py:
   916-932`) and marks each comparison arm OK iff it does **not** complete the integrated run.
   The exact composite aggregation to use at analysis time should be fixed from the frozen text
   before results are seen.
3. **Denominator after exclusions.** If some of the 5 seeds per family or some of the 8 acq reps are
   EXCLUDED, the frozen rules say exclude with reason and do not replace; whether the acceptance
   threshold then applies to the reduced denominator (with its wider CP CI) or fails outright is not
   explicitly stated. Framework default: apply the frozen threshold to executed units and report the
   CI on the reduced n.
4. **Environment deviation.** `environment_fingerprint` records that the Hybrid venv (numpy 2.4.3 /
   torch 2.15.0+cpu) runs the substrate sims while the Icarus-repo protocol review requires the
   Icarus venv (numpy 1.26.4, no torch) — an explicit recorded deviation to close Icarus-side. Carry
   it into any cross-repo comparability statement.
5. **Authorization vs frozen flags.** The frozen preregistration keeps `execution_authorized: false`
   by design; execution authority lives only in the external record
   `authorization/gate2_v2_authorization_2026-11-13.json`. The audit must treat the frozen flag as
   intentionally false, not as a missing authorization.

## Owner adjudications of the ambiguities (recorded 2026-11-13, in conversation)

Proposed interpretations by the SiR project owner — **not amendments to the frozen protocol; where
the protocol already specifies an answer, its wording takes precedence:**

| Ambiguity | Owner-adopted treatment |
|---|---|
| NOT EVALUATED vs missing artefact | Distinguish a genuinely unexecuted criterion from missing evidence for an expected execution. Missing required evidence must not become a PASS. |
| E2E composite formula | Apply the frozen formula exactly; no alternative scoring after seeing results. |
| Post-exclusion denominators | Never replace excluded units; preserve the preregistered denominators and report exclusions separately. |
| Icarus environment deviation | Compare the actual environment against the preregistered environment requirements; document deviations and assess implications without automatically invalidating or excusing results. |
| `execution_authorized:false` | Intentional frozen state; human authorization is a separate external execution control (the record in `authorization/`). |

## Evidence-layer separation (owner directive, 2026-11-13)

Three layers stay separate until the final audit: (1) **historical evidence** — the v1 execution
(NOT QUALIFIED, 2026-11-12, immutable); (2) **design evidence** — frozen v2 package, independent
reviews, remediation, WP7; (3) **outcome evidence** — the running v2 execution. No layer is read
into another.

## Agreed post-execution sequence (owner directive, 2026-11-13)

1. Verify execution completion and process status. 2. Preserve the raw output directory unchanged.
3. Verify all attempt histories, hashes and journal chains. 4. Audit the 93 units against WP7.
5. Recompute the frozen statistics independently. 6. Adjudicate A, B, C, D, E and E2E separately.
7. Determine whether SiR M1 qualifies. 8. Only then decide the next architectural milestone.

Boundary preserved: even if M1 passes, that establishes only the specific capabilities this
experiment demonstrates — not general intelligence or frontier-model status, and not Level 2.

## Stopped as instructed
Documentation delivered; no execution, no modification, no outcome assumed, no M1/Level 2 claim.
