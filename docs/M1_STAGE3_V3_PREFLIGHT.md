# V3 Preflight — design summary (M1-STAGE3-V3 execution-safety path)

Full detail and verification: `docs/M1_STAGE3_V3_PREFLIGHT_VERIFICATION.md`.

- `run_matrix_v2` dispatches on the manifest `record`: `FROZEN_PROTOCOL_MANIFEST_V3` →
  `preflight_v3` + `verify_authorization_v3`, with `--out` pinned to `results/m1_stage3_v3`
  before any substrate is constructed. All other manifests → the frozen v2 path.
- `preflight_v3` is read-only on the package: exact manifest record/protocol/version, every
  pinned file hash, `--expect-prereg-sha256` + manifest-bound prereg/seed hashes, freeze-state
  `execution_authorized=false`, criteria A–E + E2E, exact v3 unit families, 30 carried units
  incl. fresh `resume-twin-seed200`, unseeded conditional re-probes, frozen substrate constants
  (41.5 Hz / readout 10331 / 150,000-spike ABSOLUTE guard), v1+v2 immutability. Any failure →
  rc 2, nothing proceeds.
- `verify_authorization_v3` fails closed on missing/malformed/relative/out-of-package records,
  rejects v2 records explicitly, binds manifest+prereg+seed+runner+coordinator SHA256, and
  requires scope `{outdir: results/m1_stage3_v3/execution, fresh_resume_twin_seed200: true,
  no_v2_evidence_reuse: true}` plus author/created/statement. Any failure → rc 3.
- The runner never writes into the frozen package except under
  `results/m1_stage3_v3/execution/` with a matching record. Source changes require a new freeze.

Execution remains unauthorized at every layer. M1 NOT QUALIFIED; SiR Level 1.
