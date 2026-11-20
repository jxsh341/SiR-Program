# V3 Package Freeze Report — M1-STAGE3-V3 (FREEZE ONLY, NOT EXECUTED)

**Frozen at:** 2026-11-14 · **By:** `scripts/stage3_freeze_v3.py` under
`authorization/v3_package_freeze_2026-11-14.json` (user directive: package freeze only).

## Frozen artifacts (`results/m1_stage3_v3/`)

`FROZEN_PROTOCOL_MANIFEST.json`, `preregistration.json`, `seed_manifest.json`,
`validation_report.json`. **Authoritative SHA256 for every pinned file lives in the
manifest's `pinned_file_sha256` (72 files, posix paths)** and in the freeze chat summary;
this report and the freeze authorization record are themselves pinned by the manifest.

The manifest pins **72 files**: the three artifacts + freeze script + all `src/m1/*.py`
(runner `a232bff0…`, coordinator `0b848c28…`, ledger `65c8c9d5…`), all tests, all
`docs/M1_STAGE3_V3*.md`, all authorization records, and the immutable v1/v2 manifests and
v2 audit/execution manifests.

## Scope frozen

- **30 carried units** (29 never-begun v2 units + fresh `resume-twin-seed200`; its v2 attempt
  is permanently closed). Families: resume-twin ×5, restart-from-scratch ×5, e2e ×5,
  e2e-als-only ×5, e2e-icarus-only ×5, e2e-stateless ×5.
- **B/C re-probes: NOT seeded** — conditional on a preregisterable R2-driven change; none exists.
- **A/D families excluded** per the R1 impact rule (their execution paths are unmodified).
- Criteria, statistics (Clopper–Pearson per criterion, no pooling, missing = failed,
  denominators preserved), execution restrictions, guard (150,000 spikes, absolute), substrate
  baselines: carried unchanged from the frozen v2 preregistration.
- Instrumentation contract: journal schema + consistency invariants + the V3-C1 coordinator
  events; E feasibility gate (EXCLUDED twins can only yield FAIL/NOT EVALUATED — review-verified).

## Freeze-time verification (all re-run independently after writing)

1. **Freeze-check:** 0 mismatches across all 72 pinned hashes.
2. **Validation reproduced:** full test suite **256 passed, 5 skipped, exit 0**
   (reference substrates only; no spike guard, no real-substrate acquisition, no experiment).
3. **Preservation:** v1 and v2 manifest pinned files intact; crashed v2 `execution/`
   byte-identical to `audit/v2_execution_manifest.json`.
4. **`execution_authorized: false`** in manifest and preregistration; **no `execution/` dir
   exists**; a direct runner invocation on the v3 package **fails closed** (preflight exit 2).
5. **Review references recorded:** consolidated independent review, V3-C1 discharge
   verification, package plan, R2 investigation findings.

## Known execution-time delta (recorded in the manifest)

The runner's preflight is v2-bound (v2 manifest path, v1 supersedes check, v2 unit-family
count). A v3 preflight must be added under the **separate execution authorization** before any
v3 run. At freeze this fails closed — no v3 execution is possible.

## Boundary

Package freeze ≠ execution authorization. Next gate: user inspects the manifest/hashes above,
then issues a separate execution authorization binding protocol hash + seed-manifest hash +
runner/source hashes + scope. No substitutions after authorization. M1 NOT QUALIFIED;
SiR Level 1 — Experimental Integration.
