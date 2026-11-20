# Consolidated Independent Review #2 — V3 Builder / Preflight Remediation

**Sequence position:** remediation (authorized) → re-freeze → **this review** → fresh execution
authorization (owner). Reviewer re-ran every check independently; no artifact was modified.

## What was remediated (the three execution blockers)

| Blocker | Resolution | Evidence |
|---|---|---|
| B1 — v2 plan builder cannot build a v3 plan | `build_plan_v3` (v3-specific; requires only the 7 v3 allocation keys) | probe: `build_plan_v3(prereg_v3, seeds_v3)` OK; `build_plan_v2` still raises `KeyError` on the v3 package (unchanged v2 path) |
| B2 — unit builder emits 93 units incl. A/D | `build_units_v3` + `V3_EXCLUDED_FAMILIES` blocklist + exact-set check | probe: exactly 30 units, 6 families, ids == `carried_units`; A/D reintroduction → refused; B/C reintroduction → refused; missing/extra unit → refused |
| B3 — seed manifest incomplete for unit records | v3 allocation schema completed in the seed manifest (`als_torch_seeds`, `retrieval_probe_seeds`, `wrongcue_probe_seeds`); rep-level allocations deliberately absent and documented | freeze-time check `v3_unit_set_equals_authorized_carried_units`; seed manifest records `allocation_schema.required_by_v3` / `deliberately_absent` |

## Independent recomputation (reviewer's own probes, fresh process)

- 81 pinned files: **0 mismatches**.
- `build_units_v3` → 30 units; ids **equal** the frozen `carried_units`; families exactly
  {resume-twin, restart-from-scratch, e2e, e2e-als-only, e2e-icarus-only, e2e-stateless};
  all `kind=task`.
- Adversarial refusals: missing unit → refused; extra unit → refused; A/D family → refused
  (`excluded families must not enter the v3 plan`).
- `preflight_v3` on the frozen package: **ok, zero failed checks**; scope checks present:
  `v3_units_constructible`, `v3_unit_count_30`, `constructed_units_equal_carried_units`,
  `no_excluded_families_in_v3_plan`, `no_ad_or_control_units`, `all_units_are_task_kind`.
- CLI fail-closed: `--preflight-only` → rc 0; no authorization → rc 3 `not_authorized`;
  v2 gate-2 record → rc 3 `authorization_failed`. **No `execution/` directory created.**
- **No criterion weakening:** v3 `criteria`, `statistics`, `end_to_end.acceptance` and
  `execution_restrictions` are byte-identical to the frozen v2 preregistration.
- E gate + journals/provenance: the runner still excludes an unrecoverable twin
  (`recovery_not_established` → EXCLUDED, never a pass) and persists the full resume-child
  sub-flags; per-attempt journals and provenance are unchanged from the reviewed implementation.
- Tests re-run by the reviewer: **286 passed, 5 skipped, exit 0** (15 builder + 15 preflight
  modules included).
- Preservation: v1 + frozen-v2 pinned files intact; crashed v2 execution byte-identical;
  `execution_authorized: false` in manifest and preregistration.

## Frozen package identity (authoritative after the re-freeze)

| Artifact | SHA256 |
|---|---|
| FROZEN_PROTOCOL_MANIFEST.json | `fee1013f2a53773c5474505bee32c3c1bae54f838dd0ab5b617e3d084cbca9c3` |
| preregistration.json | `9397d80cbeb0bfadd1a69b661fc7bea1639bbd081a60867bfeb23d44d0d320e6` (unchanged) |
| seed_manifest.json | `125c5234421d480d426c52996b227057daa2d18f155ff53df2e0b619ec5870f6` |
| runner `src/m1/stage3_matrix_v2.py` | `6e96f0ee1144c37e5c092a5653125c7d386c6e719bc3fda2f4f48d14dce3d5f2` |
| coordinator `src/m1/coordinator.py` | `0b848c28a088b45bf69b13d588116a2d32908bc912a2f28f7addf78bfe842311` (unchanged) |

81 pinned files; freeze-check 0 mismatches. (This review document is written after the freeze
by sequence design, so it is not itself pinned; it binds the hashes above.)

## Verdict: **PASS**

All three blockers are closed by construction and by refusal tests; scope is enforced in code,
not merely declared; acceptance criteria are unchanged; execution remains unauthorized at every
layer.

**Standing scientific note (unchanged):** the e2e acceptance endpoint
`obstacle_replanned` may fail because v2 showed obstacle injection did not necessarily produce
a replan. That is a legitimate architectural finding, not a reason to weaken the criterion.

**Next gate:** a fresh execution authorization from the owner binding the five hashes above.
M1 NOT QUALIFIED; SiR Level 1 — Experimental Integration.
