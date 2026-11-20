# V3 Preflight — execution-safety path for M1-STAGE3-V3 (design + verification)

**Scope:** `authorization/v3_preflight_source_modification_2026-11-14.json` — preflight
implementation only. No experiment, no real-substrate acquisition, no execution authorization.

## Design (`src/m1/stage3_matrix_v2.py`)

`run_matrix_v2` dispatches on the manifest `record`: `FROZEN_PROTOCOL_MANIFEST_V3` routes to
the v3 path and pins `outdir` to `results/m1_stage3_v3` **before any substrate is constructed**;
anything else keeps the frozen v2 path (`preflight_v2` + `verify_authorization`).

- **`preflight_v3`** (read-only on the package): parses manifest/prereg/seeds (malformed →
  fail closed); checks record/protocol/version; verifies **every pinned file** (missing or
  mismatched → fail closed); verifies `--expect-prereg-sha256` and the manifest-bound prereg and
  seed hashes; checks freeze-state `execution_authorized=false`; criteria A–E + E2E; v3 unit
  families exactly; 30 carried units incl. fresh `resume-twin-seed200` (5 resume-twins);
  conditional B/C re-probes unseeded; fresh-instance rule; threshold 41.5 / readout 10331 /
  guard 150,000 ABSOLUTE; v1 and v2 packages still byte-immutable.
- **`verify_authorization_v3`**: absolute path, record exists and parses, record is not a
  pinned file and lives outside the frozen package; `protocol_id == M1-STAGE3-V3`;
  **explicit v2 rejection** (protocol_id `M1-STAGE3-GATE2`, gate2 flags, or v2 outdir in scope);
  `authorized` + `execution_authorized` true; binds manifest, prereg, seed-manifest, runner
  **and coordinator** SHA256 to the actual files and the manifest pins; scope must name
  `results/m1_stage3_v3/execution` (and match `--out`), `fresh_resume_twin_seed200: true`,
  `no_v2_evidence_reuse: true`; author/created/statement metadata required. Any failure → rc 3,
  nothing executes.

## Fresh resume-twin-seed200 identity

The v3 unit `resume-twin-seed200` is a **fresh v3 attempt**: it appears in the v3 seed manifest's
`carried_units`, executes only under `results/m1_stage3_v3/execution/` (outdir pinned), and the
authorization record must explicitly assert `fresh_resume_twin_seed200` + `no_v2_evidence_reuse`.
The damaged v2 attempt stays in the immutable v2 execution evidence and is never read,
inherited, or resumed by v3.

## Verification (tests/test_m1_stage3_v3_preflight.py — 12 tests, read-only on the package)

- preflight passes on the intact frozen package (all 74 pins, hashes, scope checks);
- tampered pin → fail; missing pinned file → fail; malformed prereg → fail; wrong
  `--expect-prereg-sha256` → fail;
- valid synthetic v3 execution record → accepted; v2 gate-2 record → **rejected**
  (`rejects_v2_records`); malformed record → fail closed; tampered runner-hash binding → fail;
  scope pointing at the v2 outdir or dropping `no_v2_evidence_reuse` → fail;
- `run_matrix_v2` dispatch: v3 manifest + preflight-only → rc 0 (hashes verified, no substrates
  loaded); v3 + no authorization → rc 3; v3 + v2 record → rc 3 authorization_failed; no
  `execution/` dir is ever created by refused runs; v2 default path still uses `preflight_v2`.

Freeze-time note: the freeze script runs the suite with the preflight module ignored (it
validates the frozen package in place, so it runs post-freeze); full-suite result including
the preflight module is recorded in the post-freeze verification chat summary. The source
change invalidates the previous freeze per the invalidation rule → the package is re-frozen
with a new manifest; new hashes are reported in the freeze summary.

**Execution remains unauthorized.** M1 NOT QUALIFIED; SiR Level 1.
