# M1 Stage 3 Gate 2 — F1–F4 Fix Implementation Record (for the second read-only review)

Implements the four release-blocking findings of `docs/M1_STAGE3_GATE2_ADVERSARIAL_SAFETY_REVIEW.md`
in `src/m1/stage3_matrix.py` (not freeze-pinned; frozen protocol untouched — `freeze-check`
FREEZE_INTACT=True before and after). Adversarial tests: `tests/test_m1_stage3_runner_recovery.py`
(6 tests) + updated `tests/test_m1_stage3_runner_safety.py` — 13/13 pass, full suite green.
No experiment was executed; no substrate was loaded by any test (factories injected).

## F1 — Authorization provenance → CLOSED
`verify_authorization` now requires: record exists and is readable (fails closed, no traceback);
absolute path OUTSIDE `results/m1_stage3/`; not one of the freeze-pinned files; fields
`author`, `created`, `scope`, `statement`; `authorized: true`; `protocol_id`; and exact
`runner_sha256` / `prereg_sha256` / `seed_manifest_sha256` re-verified against the frozen
manifest and the runner file's own hash. Tests: valid external record passes; record path inside
the frozen outdir refused; missing record refused without exception; missing `author` refused.

## F2 — Runtime failure containment → CLOSED
The Icarus guard raises (`fly/api.py:399`), so `classify_exception` maps any
`LifecycleError` / "stability guard fired" exception to **GUARD_FIRED** (frozen precedence 1);
all other exceptions → FAILED with the error recorded. `execute()` wraps every unit in
try/except: the unit is finished with its taxonomy status and the matrix CONTINUES — no silent
abort. `KeyboardInterrupt` → unit marked INTERRUPTED, evidence flushed atomically, exit 130.
Test: guard raised on rep 0 → `acq-rep0` GUARD_FIRED with the spike-count error recorded, rep 1
still ran COMPLETED, results file contains both, rc=0.

## F3 — Partial execution recovery → CLOSED
`UnitLog` (units.json) with atomic tmp+os.replace writes on every transition; explicit state
machine PENDING → RUNNING → COMPLETED | GUARD_FIRED | FAILED | INTERRUPTED | EXCLUDED.
Completed/final units are never re-run (no duplicate acquisition); a run with open units and no
`--resume` exits 4 (PARTIAL_RUN_DETECTED) running nothing; `--resume` re-attempts an open unit
only as a NEW attempt id (`.r1`) with a FRESH adapter instance (never an unknown/partially
mutated substrate), max one resume attempt, then EXCLUDED ("substrate history uncertain").
Tests: interrupt mid-run → INTERRUPTED (never COMPLETED); restart without --resume runs zero
units (call-count assertion); restart with --resume uses attempt `.r1` and a fresh adapter
(3 adapters created for 2 reps); attempts exhausted → EXCLUDED without re-running.
Also fixed during implementation: the ALS seed now comes from the unit record (`seeds[1]`), not
iterator order, so a resumed unit in a new process gets exactly its recorded seed (tested).

## F4 — Evidence integrity → CLOSED
Every unit record carries: `protocol_sha256`, `runner_sha256`, `seed_manifest_sha256`,
`unit_id`, `attempt_id`, `attempts`, full `seeds`, `adapter_instance_id`, `kind`, `status`,
`outcome` (incl. `journal_hash`); results are rewritten atomically (tmp+os.replace) after EVERY
unit, and `stage3_results.json` carries the provenance header. Test asserts all fields present
on every unit record.

## Verification state
- `pytest tests/test_m1_stage3_runner_recovery.py tests/test_m1_stage3_runner_safety.py`: 13/13 PASS.
- Full suite `pytest tests/`: exit 0.
- `freeze-check`: FREEZE_INTACT=True (frozen protocol, seed manifest, validation report and
  prereg tool all byte-identical).
- `execution_authorized` remains `false` in the frozen preregistration; no authorization record
  exists; Gate 2 remains NOT GRANTED; M1 not demonstrated.

## For the second read-only review
Please re-examine `src/m1/stage3_matrix.py` against this record and explicitly close or reject
each of F1–F4, per the formal safety-rejection requirement.
