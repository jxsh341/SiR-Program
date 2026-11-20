# Execution Refusal — M1-STAGE3-V3 (2026-11-14)

**Decision: REFUSED. No substrate constructed, no acquisition, no unit executed, no frozen
artifact modified.** Basis: the execution authorization's own rules — *"Any mismatch means
immediate refusal. Do not repair, substitute or silently regenerate frozen artifacts"* and
*"Do not introduce additional experimental units"*.

## What WAS verified (all passed)

| Check | Result |
|---|---|
| Manifest hash binding | `06d0348f…` MATCH |
| Preregistration hash binding | `9397d80c…` MATCH |
| Seed manifest hash binding | `ce85b43b…` MATCH |
| Runner hash binding | `5d38cd0e…` MATCH |
| Coordinator hash binding | `0b848c28…` MATCH |
| All 78 pinned files | 0 mismatches |
| V3 preflight (CLI, `--preflight-only`) | rc 0, ok |
| V2 authorization against v3 package | rc 3, `rejects_v2_records` |
| `results/m1_stage3_v3/execution/` | absent |

## Blocker B1 — the frozen plan builder is v2-bound

`build_plan_v2(prereg_v3, seeds_v3)` raises **`KeyError: 'rep_probe_seeds'`** (probe):
the v2 builder requires the full v2 acquisition allocation set (`rep_probe_seeds`,
`rep_wrongcue_seeds`, `retention_blank_reps`, `icarus_acquisition_reps`), which the v3 seed
manifest — correctly scoped to the v3 units — does not contain. The frozen package cannot
build an execution plan at all.

## Blocker B2 — unit construction is not scope-bound to V3

`build_units_v2` derives units from the module-level `TASK_FAMILIES` (17 families → the 93-unit
v2 matrix, including every A/D family), **not** from the v3 preregistration's `unit_families`.
Even with B1 repaired, the frozen runner would emit 93 units, violating the authorized
30-unit scope and the frozen "A/D excluded" rule.

## Blocker B3 — the frozen seed manifest is incomplete for the runner's unit records

Missing allocation keys required by the unit dicts: `als_torch_seeds`,
`retrieval_probe_seeds`, `wrongcue_probe_seeds` (plus the rep-level keys of B1, which are out
of v3 scope and must simply not be required). Repairing this means editing a **frozen,
hash-bound artifact** — explicitly prohibited under the current authorization.

## Minimal remediation (requires a new, narrowly scoped authorization)

1. `build_plan_v3` / `build_units_v3`: plan from the v3 prereg's `unit_families` and a
   **complete** v3 seed manifest; exactly 6 families × 5 env seeds = 30 units whose
   `unit_id`s equal the authorized `carried_units` set; rep-level acquisition allocations not
   required (out of scope).
2. `preflight_v3` scope check: construct the unit set from the frozen package and require
   **exact equality** with the authorized carried units — extras or missing units fail closed,
   so scope is enforced by code, not merely declared in the record.
3. Tests: unit-set equality; refusal when a family/seed is added or removed; A/D exclusion;
   30 units with the expected ids; per-unit E gate disposition preserved.
4. **Re-freeze** (new prereg / seed-manifest / manifest hashes) → owner re-issues the
   execution authorization binding the new hashes. No substitutions.

## Material scientific note (not a blocker)

The e2e acceptance endpoints require `obstacle_replanned` and `plan_changed_after_perturbation`.
Per the R2 findings, obstacle-triggered replanning may not occur on the executed route (the v2 C
failure) — so a v3 run may legitimately produce an E2E FAIL. The E per-unit gate (V2-F6:
`recovery_not_established` → EXCLUDED, never a pass) and full journal/provenance persistence are
already implemented in the frozen runner.

**State:** M1 NOT QUALIFIED; SiR Level 1. Execution remains unauthorized and unexecuted.
