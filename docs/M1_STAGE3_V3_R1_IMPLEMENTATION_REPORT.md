# R1 Implementation Report (post-authorization `r1-source-modification-2026-11-14`)

**Scope honored:** only `src/m1/stage3_matrix_v2.py`, `src/m1/attempt_ledger.py`,
`tests/test_m1_stage3_v3_ledger_integrity.py` (new), and the authorization record were touched.
No ALS/Icarus/v1/frozen-v2/execution-evidence changes; no experiments; no v3 freeze.

## New hashes (runner hash changes — expected and required by governance)

- `src/m1/stage3_matrix_v2.py` (runner): **NEW `332298dd8a220d160e0ae288d9da8c6c6eac71d533102c3fa505a2fb8bd9093a`**
  (was `78b3faa1249e0b9db866d02b21f061e81aae1bca86a3b7eb1f4f965d3bd45a0f`, preserved in the v2
  manifest note, the authorization record, and every v2 ledger begin's `runner_sha256`)
- `src/m1/attempt_ledger.py`: `65c8c9d5fa16d2ddf80729f380feb53c374bd42d16c4ae79073666c7b4c25fe2`

## What changed

`attempt_ledger.py` — transactional append (S2): candidate history fully validated
(`_validate_events`) **before** any durable write; write-all loop (`_write_all`, C-T1); fsync;
failed/partial write rolled back with ftruncate+fsync (rollback itself durable). `load()` now
quarantines verbatim (`attempts.jsonl.corrupt-<ts>`, directory fsynced) and refuses on torn tail
(C-T2), invalid JSON, or validation failure — fail-closed semantics of `_validate` unchanged.

`stage3_matrix_v2.py` — status routing (S1): `EXCLUDED` from a unit runner is no longer an
`attempt_end` status; the loop emits a schema-valid terminal end (`FAILED` with
`disposition:"EXCLUDED"`) **first**, then `attempt_excluded` (C-T3: crash between the two leaves
FAILED — conservative). Containment (S3): all four ledger appends go through `_append_guarded`;
a ledger rejection raises `_InfraFault` → fault record in `infrastructure_faults.jsonl` **and**
stderr → `execute_v2` returns **rc 7** (`LEDGER_FAULT`, verified distinct from 0/4/5/6/130).

## Test evidence

- New `tests/test_m1_stage3_v3_ledger_integrity.py`: **12/12 PASS** — static status-literal lint,
  valid-status replay, EXCLUDED-as-end never durable, exclusion sequence, C-T3 crash-between
  records → FAILED, C-T1 short-write rollback (file bytes unchanged), validation-failure rollback,
  C-T2 torn-tail + invalid-JSON quarantine (verbatim copy, fail-closed), journal tamper detection,
  mixed-ledger derived view, infra-fault guard (rc 7 free, fault file + stderr, nothing durable).
- Stage-3 suites (`v2_remediation`, `runner_safety`, `runner_recovery`, `remediation` + new file):
  **49 passed, 2 skipped** (51 collected; the 2 skips are opt-in real-Icarus).
- **Full suite: 250 collected, 245 passed, 5 skipped, exit 0.** No test executes acquisition.

## Immutability re-verified after implementation

- Frozen v2 pinned files (`preregistration.json`, `seed_manifest.json`, `validation_report.json`,
  `scripts/stage3_prereg_v2.py`): **0 mismatches**.
- Crashed v2 `execution/` (5 files vs `audit/v2_execution_manifest.json`): **byte-identical**.
- v1 pinned files: **0 mismatches**.

## A/D impact (plan §7)

Diff touches only status routing, append guarding, and ledger IO. Acquisition/outcome/classify
functions (`run_acquisition_rep_v2`, `_t1_acquire_task`, `_pre_pick_retrieval`, `run_task_unit_v2`
outcome computation, `classify_units`) unmodified; mixed-ledger replay test proves derived views
unchanged. A/D remain valid within their v2 claim boundaries; if the independent implementation
review finds any diff in those paths, the v3 rule (re-run A/D controls at frozen denominators)
applies automatically.

## Next gate (not done here)

Independent review of THIS implementation and test evidence → record verdict → separate human
authorization → only then v3 preparation. **Halt rule stands: no validated R1, no v3.**
M1 remains NOT QUALIFIED; v2 evidence immutable; SiR remains Level 1.
