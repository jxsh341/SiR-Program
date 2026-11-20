# Independent Review — R1 / R2 / R3 Recovery Package (SiR M1 Stage 3)

**Method:** read-only verification of the three documents against the runner/ledger source, the
immutable crashed v2 execution, and the Gate 2 review record. **This review approves preparation
only — it does NOT authorize source modifications, a preregistration freeze, or any execution.**

Documents under review: `docs/M1_STAGE3_V3_R1_LEDGER_REMEDIATION_SPEC.md`,
`docs/M1_STAGE3_V3_R2_BC_FAILURE_INVESTIGATION.md`,
`docs/M1_STAGE3_V3_R3_RECOVERY_EXPERIMENT_PROPOSAL.md`.

## Findings

| ID | Severity | Finding | Evidence |
|---|---|---|---|
| F-1 | info | R1 defect refs verified. The **only** invalid status producer in the runner is `stage3_matrix_v2.py:849` (`return "EXCLUDED", out`); all other status returns are schema-valid (`939` FAILED; `classify_exception` → GUARD_FIRED/FAILED; INTERRUPTED valid). The max-attempts path at `1167` already emits a **valid** `attempt_excluded` event (`attempt_ledger.py:218` schema) — the correct pattern exists; 849 is the outlier. | grep of all status literals; `attempt_ledger.py:51,203,218` |
| F-2 | info | fsync-before-validate confirmed: `attempt_ledger.py:146-147` write+fsync precedes `_validate()` at `153`; end-status validation at `203`; containment-path `ledger.append(end)` at `stage3_matrix_v2.py:1220` is unguarded. Crashed ledger is permanently fail-closed (verified: `load()` refuses). | source lines; audit check `ledger_load_fail_closed` |
| F-3 | major (R2) | **R2's H-C1 is excluded by construction.** The frozen scenario places the obstacle ON the planned route: `src/m1/scenario.py:18-33` computes `route = planner.path(...)` then `cell = route_obstacle_cell(route)` and injects there. Yet all 5 obstacle units show `n_obstacle_injections=1`, `obstacle_cell=[3,4]`, `replans=0`, `plan_changed=false`, `objective_complete=true`. Weight shifts to **H-C2**: a genuine replan-trigger/accounting limitation in the coordinator/planner. R2 must re-prioritize H-C2 (inspect what the coordinator counts as a replan vs. what the frozen criterion requires) and keep H-C1 only for the case where `route_obstacle_cell` picked a cell the *executed* path then avoided without a replan event. | `scenario.py`; audit `criteria_raw` / episode fields |
| F-4 | major (R2) | **R2's reconstruction method is overstated.** Step-level executed routes are NOT persisted: attempt journal blocks contain only runner events (`attempt_start`/`attempt_end`), `subsystem_journal` was `None` on task units, and the coordinator journal is in-memory (`coordinator.py:77`). Persisted per unit are only summary fields (`steps`, `replans`, `plan_changed`, `obstacle_cell`, `objective_complete`, `state_hash`, `journal_hash`). The **planned** route IS statically recomputable (planner has no randomness/seed usage — `planner.py` `Planner.path`/`plan` deterministic given the seeded env). Required amendment: planned route via static deterministic computation; executed path only from persisted summaries; **add a v3 provenance requirement to persist the full coordinator episode journal per attempt.** | `units.json`/`stage3_results_v2.json` outcome keys; journal block dump; `coordinator.py` |
| F-5 | minor (R1) | Add a static check asserting every status literal in the runner ∈ `ATTEMPT_END_STATUSES` ∪ {EXCLUDED→`attempt_excluded` mapping}, so a second 849-style path cannot be introduced silently. | code scan |
| F-6 | minor (R3) | R3 sequences R1/R2 as preconditions and does not assume their success (B/C re-probes conditional on R2; E gate refuses to force a result). Make the failure branch explicit: **if R1 remediation fails review, halt — no v3.** Fold the R2 provenance upgrade (F-4) into the v3 preregistration requirements. | R3 doc §1, §3, §4 |
| F-7 | info | Tamper-suite citation in R1-S4(d): re-anchor the exact ledger/journal tamper-class enumeration verbatim from `docs/M1_STAGE3_GATE2_REMEDIATION_VERIFICATION.json` during implementation review rather than relying on counts quoted in prose. | Gate 2 docs |

## Verdicts (three separate, as required)

### R1 — Ledger remediation spec: **READY (technically complete, crash-safe, testable)**
S1–S6 are complete and correct: the defect surface is fully enumerated (F-1), crash-safe
persistence with quarantine-and-refuse preserves fail-closed (F-2), the invariant-test list covers
schema fuzz, crash injection, tamper regression and contention, and governance (new hash → review →
authorization; crashed run never resumed) is explicit. Advisory F-5 (static status-literal check)
should be folded into S4. **Approves the spec; authorizes no code change.**

### R2 — B/C investigation: **SUFFICIENT AFTER ONE REQUIRED AMENDMENT**
The B/C hypothesis structure is right and the evidence extraction is accurate, but F-3 re-prioritizes
C to H-C2 (obstacle is on-route by construction; no replan was registered despite completion), and
F-4 corrects the method: planned route via static deterministic recomputation, executed path from
persisted summaries only, plus a v3 requirement to persist the full coordinator journal per attempt.
Frozen verdicts (B FAIL 4/5, C FAIL 0/5) remain unchanged by any outcome. **Approves after amendment.**

### R3 — v3 recovery experiment proposal: **APPROVED AS DESIGN (minimal, statistically defensible, consistent with frozen rules)**
Scope is the minimum that closes the NOT EVALUATED evidence (29 E/E2E units) with B/C re-probes
gated on R2 and A/D excluded unless the R1 diff provably touches their paths; statistics identical
to the frozen plan (Clopper–Pearson per criterion, no pooling, missing = failed, 5 seeds/condition,
8 acquisitions only where touched); evidence layers stay separate; the E feasibility gate prevents
forcing a continuity result. R3 does not assume R1/R2 success — it gates on them (add the explicit
halt branch, F-6). **Design approval only: no freeze, no source change, no execution authorized.**

## Overall

The recovery package is internally consistent and does not contaminate v2 evidence: the crashed
execution, frozen v2, v1 and all audit artefacts remain byte-immutable (re-verified). Next
preparation stage (implementing R1 per the approved spec, amending R2 per F-3/F-4) may proceed to
its own independent review; any source change, preregistration freeze or execution requires its
own separate review and human authorization. No M1-qualification, Level 2, AGI or frontier claim
is made or implied.
