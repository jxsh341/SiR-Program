# M1 Stage 3 Gate 2 — Adversarial Safety Review of `src/m1/stage3_matrix.py`

**Scope: READ-ONLY review.** No code was changed; the frozen package and the runner are
byte-identical before and after this review (`freeze-check` after commit: FREEZE_INTACT=True).
Reviewer's four items, examined against the actual code and the substrate it calls.

## Verdict: **NOT YET SAFE TO AUTHORIZE** — 4 findings (F1–F4), all Hybrid-side runner fixes, no protocol change required

The 7/7 safety tests pass, but they cover the happy path and the two gates. The open
questions were about *unexpected* failures, interruption, and partial completion — and there
the runner has real gaps.

## F1 — Authorization provenance: PARTIAL
- What works: `verify_authorization` (stage3_matrix.py:112-123) binds the record to exact
  `runner_sha256`/`prereg_sha256`/`seed_manifest_sha256`/`protocol_id`, all re-verified against
  the frozen manifest — a modified record cannot weaken the protocol binding.
- Gap: nothing establishes WHO created the record. It can live anywhere — including inside
  `results/m1_stage3/` next to the protocol files — and has no author, timestamp, scope, or
  statement fields. Provenance currently rests entirely on filesystem access control.
- Required fix: require the record at an absolute path OUTSIDE the frozen outdir and not equal
  to any pinned file; require fields `author`, `created`, `scope`, `statement`; creation and
  approval remain a human action recorded outside the runner (git history + this review trail).

## F2 — Fail-closed behaviour: gates yes, runtime only by crash
- Gates are genuinely fail-closed: preflight failure → exit 2 and authorization failure → exit 3
  both happen BEFORE `torch`/`fly` are imported (proven: `NO_TORCH`/`NO_FLY` in the refused
  process, no output dir). There is no try/except anywhere in the runner (grep: none).
- Gap: the Icarus stability guard does not return a flag — it RAISES:
  `fly/api.py:399  raise LifecycleError(f"stability guard fired: {fired}")` inside `run_trial`,
  propagating through `acquire()` → `acquire_location()`. The runner's
  `acquired.get("guard_fired")` check is therefore dead code for the guard case: one guard event
  crashes the whole matrix with a traceback, and the frozen taxonomy (GUARD_FIRED = precedence 1,
  fails THAT condition, recorded) is not honoured. Same for any other unexpected exception
  (SchemaError, MemoryError, KeyboardInterrupt): abort-with-no-evidence.
- Required fix: per-unit try/except mapping exceptions to failure-taxonomy codes (GUARD_FIRED
  with spike counts, etc.), recording the unit as failed and CONTINUING the matrix per the
  frozen "incomplete reps are excluded with documented reason" rule; matrix-level abort only
  after evidence is flushed.

## F3 — Partial execution recovery: NOT SAFE
- Results are written exactly once, at the very end (`stage3_matrix.py:268`); there is no
  per-unit checkpoint, no resume logic (the only "resume" in the file is plan data), no unit log.
- Consequence: an interrupted run leaves ZERO artefacts, so a restart silently re-acquires the
  same seed blocks — duplicated experimental units, exactly what the frozen independence rules
  forbid. The runner cannot currently distinguish "unit completed" from "unit never ran".
- Required fix: after each unit, atomically append a checkpoint record
  `{unit_id, seeds, adapter_instance_id, status, outcome_sha256, journal_hash}` to a unit log
  in the out dir; on startup, read the log and refuse to re-run any unit recorded complete;
  `--resume` may re-attempt only units recorded `incomplete`, and only with an explicit flag;
  never silently restart a unit.

## F4 — Evidence integrity: INCOMPLETE
- Current per-rep records carry readouts/verdict/footprint but NOT: `protocol_sha256`,
  `runner_sha256`, `seed_manifest_sha256`, the unit id, the full seed list used, the adapter
  instance identity, or the unit's journal chain hash. `results` carries only `protocol_id`.
- Required fix: every outcome record must carry all of the above plus the per-unit
  `ExecutionJournal` hash chain; results must be written incrementally per unit (not once at
  the end), each write atomically (tmp+rename), so an interruption never loses completed units'
  evidence.

## What already withstands the review
- Preflight-before-import isolation (hash checks precede any substrate load).
- Authorization gate: runner existence + passing tests ≠ execution; exact-hash record required.
- Guarded adapter: full-drive `acquire`/`present_cue`/`erase` raise `SafetyViolation` at runtime.
- Freeze preservation: runner is outside the pinned set; `freeze-check` FREEZE_INTACT=True after
  this review commit; `execution_authorized=false` unchanged in the frozen preregistration —
  the separate authorization record is the only permission mechanism and does not rewrite it.

## Required before authorization
Fix F1–F4 in `src/m1/stage3_matrix.py` (runner is not freeze-pinned, so fixes do not drift the
protocol), re-run the safety tests plus NEW adversarial tests for each finding (guard-raises →
recorded GUARD_FIRED and matrix continues; kill -9 mid-run → restart refuses completed units,
re-runs only logged-incomplete with explicit flag; tampered auth record inside the frozen outdir
→ refused; outcome records contain all provenance fields), then independent re-review.
**Gate 2 remains NOT GRANTED; M1 remains not demonstrated.**
