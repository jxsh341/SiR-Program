# M1 Stage 3 V3 — R1 source remediation: phase-aware Icarus restoration and accurate failure classification

**Date:** 14 November 2026
**Authorization:** `authorization/v3_r1_restore_remediation_2026-11-14.json`
**Scope:** source remediation only. No experiment, no acquisition, no change to ALS, Icarus, or
historical evidence.
**Status of the completed V3 execution:** unchanged — the evidence is immutable and reproduces
identically from the ledger.

---

## 1. What the V3 execution actually established

The V3 execution completed all 30 authorized units with final dispositions:

| family | n | disposition |
|---|---:|---|
| `resume-twin` (E) | 5 | EXCLUDED — `recovery_not_established` |
| `restart-from-scratch` (E control) | 5 | COMPLETED — `control_ok` |
| `e2e` (E2E primary) | 5 | GUARD_FIRED — `LifecycleError: initialize() from running` |
| `e2e-als-only` | 5 | COMPLETED |
| `e2e-icarus-only` | 5 | GUARD_FIRED — `LifecycleError: initialize() from running` |
| `e2e-stateless` | 5 | COMPLETED |

The frozen verdict analysis (`scripts/stage3_v3_verdict_analysis.py`, read-only) derives:

**M1 NOT QUALIFIED** — A/B/C/D `NOT_EVALUATED`, **E FAIL**, **E2E FAIL**.

The E failure is scientifically correct and is not a defect: 0/5 resume twins established recovery
against the real substrate while 5/5 restart-from-scratch controls correctly failed to recover. The
frozen E gate behaved exactly as specified — an unrecoverable twin stays EXCLUDED and cannot count
as a PASS. The 5/5 controls demonstrate that restarting the environment is not equivalent to
recovering cognitive continuity; they are **not** evidence that resume works.

## 2. Root cause of the E2E failure (isolated, not inferred)

The failure is confined to the Icarus restore path, and the isolation is exact:

- Every affected unit (the two families with Icarus enabled) invoked `restore()` and hit the same
  exception.
- Every comparison unit that avoided that restore path (`e2e-als-only`, `e2e-stateless`)
  completed.
- **The spike guard never fired.** No spike counts, no `last_guard` event, no trial-level evidence.

Mechanism, verified against the actual substrate source (`fly/api.py`):

1. `FlySubstrate.export_state()` records `"phase": self.phase.value` (line 539).
2. `FlySubstrate.import_state()` restores that phase verbatim: `sub.phase = Phase(d["phase"])`
   (line 563). A snapshot taken while the substrate was RUNNING therefore imports as **RUNNING**.
3. The adapter's `restore()` then called `substrate.initialize()` unconditionally
   (`src/m1/real_icarus.py:252`).
4. `initialize()` is legal **only** from CREATED: `if self.phase != Phase.CREATED: raise
   LifecycleError(f"initialize() from {self.phase.value}")` (lines 266-268).

→ `LifecycleError: initialize() from running`. The substrate's own lifecycle contract refused the
illegal transition; the adapter violated it.

**Defect location:** `src/m1/real_icarus.py::restore()`.

## 3. Secondary defect: a lifecycle fault was reported as a safety-guard event

`src/m1/stage3_matrix.py::classify_exception` was:

```python
if "stability guard fired" in str(exc) or type(exc).__name__ == "LifecycleError":
    return "GUARD_FIRED"
```

`LifecycleError` is the substrate's **generic** lifecycle exception, raised for seven distinct
reasons (`fly/api.py:268,276,278,300,399,413,607`). Only one of them — line 399 — is the stability
guard. Labelling every `LifecycleError` `GUARD_FIRED` therefore:

- misreports the failure cause (an integration fault recorded as a spike-guard event), and
- inflates the guard-event count, which the frozen failure taxonomy treats as an absolute
  precedence-1 condition.

**Correction:** the classification is now **message-based**. Only an exception whose text contains
`stability guard fired` is `GUARD_FIRED`. That string has exactly one source in the Icarus
repository (the guard raise site), so **guard detection is preserved exactly**, while a non-guard
`LifecycleError` is now correctly `FAILED`.

## 4. The fix

### 4.1 `src/m1/real_icarus.py::restore()` — phase-aware restoration

The restore now inspects the imported phase and performs only the transitions that phase legally
allows:

| imported phase | action |
|---|---|
| CREATED | `initialize()`, then `resume()` |
| INITIALIZED | `resume()` |
| PAUSED | `resume()` |
| RUNNING | nothing — already running (`resume()` is illegal from here) |
| anything else | refused with an explicit error |

Learning is re-armed only when the adapter is configured with learning enabled, exactly as `_load`
does, so a restore never leaves plasticity armed on a probe-only adapter.

### 4.2 `src/m1/stage3_matrix.py::classify_exception()` — accurate classification

Message-based, as described in §3. Guard detection is unchanged; non-guard lifecycle violations are
now `FAILED` rather than `GUARD_FIRED`.

## 5. Regression tests

`tests/test_m1_icarus_restore_lifecycle.py` — **14 new tests, all passing**. They exercise the
**real `fly.api` substrate class**, not a mock, with a tiny in-memory 3-node matrix: no snapshot,
no acquisition, no simulation (the substrate is created, phase-advanced, exported and imported,
never run).

| coverage | tests |
|---|---|
| fresh (CREATED) | starts CREATED; `initialize()` legal from here |
| initialized (INITIALIZED) | `initialize()` illegal from INITIALIZED — the substrate's own contract |
| running (RUNNING) | `initialize()` illegal from RUNNING — the exact V3 condition |
| restored | export/import round-trip preserves the phase; restore of a RUNNING snapshot does not raise and yields RUNNING; restore of each of CREATED/INITIALIZED/RUNNING/PAUSED reaches RUNNING; locations preserved; learning disarmed when the adapter disables it |
| classification | stability-guard message → `GUARD_FIRED`; `initialize() from running` → `FAILED`; other lifecycle violations → `FAILED`; ordinary exceptions → `FAILED`; guard detected by message regardless of exception type |

The two tests that directly reproduce the V3 defect are
`test_restore_of_a_running_snapshot_does_not_raise_and_yields_running` and
`test_classify_exception_does_not_labour_a_restore_fault_as_a_guard_event`.

If the Icarus repository is not importable, the substrate-lifecycle tests are **skipped**, never
silently passed (same convention as `tests/test_m1_real_icarus.py`).

## 6. A pre-existing test failure that was corrected

`tests/test_m1_stage3_v3_preflight.py::test_run_matrix_v3_dispatch_fail_closed` asserted that the
V3 execution directory **does not exist**. That was true before the authorized V3 execution and
became obsolete afterwards — the directory now legitimately holds the completed 30-unit evidence.
The invariant is restated to preserve its actual intent: a refused run must not create an
execution directory at the requested path, and must not modify the real V3 execution evidence.
This is the same correction the v1 package made (`execution dir absent` → `evidence dir and lock
log unchanged`).

## 7. Freeze consequence — expected and required

`src/m1/real_icarus.py` and `src/m1/stage3_matrix.py` are **pinned** in
`results/m1_stage3_v3/FROZEN_PROTOCOL_MANIFEST.json` (81 files). This remediation changes their
hashes, so the v3 freeze-check reports exactly three changed files:

```
CHANGED: src/m1/real_icarus.py              1bcec356c247 -> a312a4437054
CHANGED: src/m1/stage3_matrix.py            0684ddc6f6a0 -> 0cbb32dac6f2
CHANGED: tests/test_m1_stage3_v3_preflight.py f076ccf02f7c -> cd411d32302e
```

This is the intended fail-closed behaviour: any change to a pinned file invalidates the freeze and
therefore any future execution authorization bound to the old hashes. **A re-freeze with new hashes
(R3) plus a fresh execution authorization is mandatory before any further execution.** The
completed V3 execution evidence is NOT modified.

Two v3 preflight tests consequently fail — both are the freeze-check correctly detecting the
authorized change, not a regression. Every other test in the suite passes.

## 8. Evidence preservation

- The completed V3 execution directory is untouched (all file mtimes ≤ 20:29; the remediation was
  applied after 21:00).
- The ledger still loads and validates: 30 units, 30 with final status.
- `scripts/stage3_v3_verdict_analysis.py` reproduces **M1 NOT QUALIFIED** with E FAIL and E2E FAIL
  from the immutable evidence, unchanged by this remediation.
- No ALS or Icarus repository file was modified; the Icarus repository is imported read-only.

## 9. What this remediation does NOT do

- It does **not** change any frozen acceptance criterion, statistical procedure, threshold,
  denominator, or the preregistration.
- It does **not** change the M1 verdict: **M1 remains NOT QUALIFIED; SiR remains Level 1.**
- It does **not** re-run any experiment. No acquisition was performed.
- It does **not** by itself establish that the integrated system can restore its running cognitive
  state and continue the task. That is the question R4 must answer, under a re-frozen package and a
  fresh authorization.

## 9a. R2 FINDING: a regression-test gap in the classification fix, and its remediation

**Date:** 14–15 November 2026. **Origin:** the R2 independent code verifier, by mutation testing.

The R2 verifier applied two mutations to a scratch copy of the sources and required the lifecycle
test file to fail for each. Mutation 1 (revert `restore()` to unconditional `initialize()`) killed
**4** tests — the fix is genuinely pinned. Mutation 2 (revert `classify_exception` to the old
type-based rule) killed **0** tests.

**Root cause.** The classification tests exercised a local fake class named `_LifecycleError` —
with a leading underscore. The old rule was `type(exc).__name__ == "LifecycleError"`, which does
**not** match `_LifecycleError`, so the fake could never observe the rule it was supposed to guard.
The fake's own docstring claimed *"Same class name as fly/api.py:50, so type-based matching would
fire"* — that claim was false.

**The production defect was nonetheless real.** The substrate's actual exception class **is** named
`LifecycleError` (`fly/api.py:50`), and it is raised at seven sites, of which exactly one
(`fly/api.py:399`, `stability guard fired: ...`) is a guard event. The old rule therefore classified
the genuine V3 restore fault `initialize() from running` as `GUARD_FIRED` in production, which is
what corrupted the V3 guard-event count. The **fix is correct**; what was missing was a test that
could detect a regression to the old rule.

**Remediation.** `tests/test_m1_icarus_restore_lifecycle.py` now imports the **real**
`fly.api.LifecycleError` (already imported at line 45) and adds three tests:

| test | pins |
|---|---|
| `test_classify_exception_on_the_real_substrate_exception_type` | the real class with `"initialize() from running"` → `FAILED`; fails if the type-based rule returns |
| `test_classify_exception_detects_a_real_guard_event_from_the_substrate_type` | the real class with a genuine guard message → `GUARD_FIRED` (guard detection preserved) |
| `test_classify_exception_on_real_substrate_type_leaves_other_violations_failed` | the real class with the other four substrate lifecycle messages → `FAILED` |

The `_LifecycleError` fake's docstring was corrected to state that it is deliberately **not** the
substrate's type, and why.

**Verification.** Mutation testing, repeated on a scratch copy after the fix:

| mutation | before the fix | after the fix |
|---|---|---|
| M1 — revert `restore()` to unconditional `initialize()` | 4 tests fail | 4 tests fail |
| M2 — revert `classify_exception` to the type-based rule | **0 tests fail** | **2 tests fail** |

Both fixes are now pinned by tests that fail when the fix is reverted. Suite state: **301 passed,
5 skipped, 2 failed** — the two failures remain exactly the expected freeze-integrity checks
(`test_preflight_v3_passes_on_frozen_package`, `test_run_matrix_v3_dispatch_fail_closed`), and the
v3 pinned-file mismatch set remains exactly the three authorized files.

This finding is recorded rather than silently repaired: the reviewer's item 6 ("the 14 regression
tests genuinely exercise the relevant paths") was, for the classification fix, **FAIL** as first
written. It is now PASS by the same mutation criterion.

## 10. Remaining gates

| gate | status |
|---|---|
| R1 source remediation | **COMPLETE** (this document) |
| R1 regression-test gap (found by R2, fixed, re-verified) | **COMPLETE** (§9a) |
| R2 independent verification | IN PROGRESS — independent code verification and governance audit re-dispatched after a provider rate-limit (HTTP 429) killed the first auditor before it reported |
| R3 re-freeze with new hashes + independent review | PENDING — required before any execution. Infrastructure built and dry-run verified: `scripts/stage3_freeze_v4.py`, design in `docs/M1_STAGE3_V4_DESIGN.md` |
| Fresh execution authorization binding the new hashes | PENDING |
| R4 targeted execution of the 10 affected E2E units | PENDING — 20 settled units preserved, 5 resume-twin exclusions visible |

**The scientific position is unchanged: M1 NOT QUALIFIED, SiR Level 1.**
