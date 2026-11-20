# M1 Stage 3 — R2 Independent Verification Report

**Date:** 15 November 2026
**Subject:** R1 source remediation (phase-aware Icarus restoration + accurate failure classification)
**Authorization under review:** `authorization/v3_r1_restore_remediation_2026-11-14.json`
**Verdict:** **PASS WITH FINDINGS** (code verification: PASS WITH FINDINGS, independent reviewer;
governance/evidence audit: PASS, executed by the parent with read-only commands after the
independent auditor was killed by a provider HTTP 429 before it reported)

---

## 1. Summary

The R1 remediation is **correct** against the real Icarus API, and both fixes are now pinned by
regression tests that fail when the fix is reverted. One defect in the remediation's own test
suite was found by the independent reviewer and has been fixed and re-verified (§4). Two residual
robustness gaps in the restored-substrate behaviour were found; both are **outside R1's authorized
scope** and are recorded here for a separate decision (§5). One is latent; one affects the
*fidelity* of evidence that V4 would collect, though not V4's acceptance endpoints (§5.2).

**M1 remains NOT QUALIFIED. SiR remains Level 1. No execution is authorized.**

## 2. Independent code verification — items 1–7

Performed by an independent reviewer (read-only; all mutation work on scratch copies, import
provenance verified in each copy). The repo was modified by the parent *during* the review (the
§4 test-gap repair); the reviewer re-ran all probes and mutations against the current file and
preserved the original 14-test version for the record.

| # | item | verdict | evidence |
|---|---|---|---|
| 1 | phase-aware restoration against the actual Icarus API | **PASS** | real class, module identity confirmed: `FlySubstrate class: <class 'fly.api.FlySubstrate'> module: fly.api`. All four importable phases restore to RUNNING: `created → initialize() calls=['created'], resume() calls=['initialized']`; `initialized → initialize() calls=[], resume() calls=['initialized']`; `running → initialize() calls=[], resume() calls=[]`; `paused → initialize() calls=[], resume() calls=['paused']` |
| 2 | `initialize()` NOT invoked on a RUNNING import | **PASS** | instrumented the real `FlySubstrate.initialize`/`resume` by wrapping the class methods: `initialize() call count on a RUNNING import == 0`. The substrate's own contract still refuses the illegal transition: `LifecycleError('initialize() from running')` |
| 3 | learning arming after restoration | **PASS** | `learning_enabled=False → learning.enabled: False`; `learning_enabled=True → learning.enabled: True`. See Finding A for the armed-snapshot edge case |
| 4 | fresh (CREATED) and INITIALIZED behaviour | **PASS** | `fresh → created`; `initialize() → initialized` (exactly one call); `resume() → running`; `restore(INITIALIZED export) → running` with `initialize() calls=[]` |
| 5 | classification correction + genuine guard events still detected | **PASS** | a **real** guard event was triggered through the substrate's own raise site `fly/api.py:399` (`'stability guard fired: max_spikes_per_trial exceeded: 38 > 0'`) → `GUARD_FIRED`. The real V3 fault (`'initialize() from running'`) → `FAILED`. All five other real `LifecycleError` raise sites → `FAILED`. Repo-wide grep: exactly **one** occurrence of the guard string, at `fly/api.py:399` |
| 6 | mutation testing — the tests genuinely exercise the paths | **PASS (after repair, §4)** | M1 kills 4 tests, M2 kills 2 tests, both exit 1. Baseline 17 passed |
| 7 | V3 execution dir, ledger and historical evidence unchanged | **PASS** | execution-dir tree hash identical before and after all probes (`2099e442a635…`); whole v3 dir identical (`cc081fe0b689…`, 14 files); all 9 execution files byte-identical including all 5 `resume-twin-seed*.json` checkpoints; v1/v2 results dirs unchanged; Icarus repo `git status --porcelain` empty at `135a8d6` |

### The two failing tests — expected freeze-integrity failures, NOT implementation regressions

```
FULLSUITE_EXIT=1
FAILED tests/test_m1_stage3_v3_preflight.py::test_preflight_v3_passes_on_frozen_package
FAILED tests/test_m1_stage3_v3_preflight.py::test_run_matrix_v3_dispatch_fail_closed
2 failed, 301 passed, 5 skipped
```

The freeze-check mismatch list (81 pinned files checked) is **exactly the three authorized files**:

```
CHANGED: src/m1/real_icarus.py               1bcec356c247 -> a312a4437054
CHANGED: src/m1/stage3_matrix.py             0684ddc6f6a0 -> 0cbb32dac6f2
CHANGED: tests/test_m1_stage3_v3_preflight.py f076ccf02f7c -> cd411d32302e
```

and the preflight reports exactly those three as not-ok. The lifecycle test file is **not**
freeze-pinned, so the §4 repair added no fourth mismatch.

**Classification: expected freeze-integrity failures.** A pinned file's hash changed, so the
freeze-check correctly invalidates the freeze — which is exactly the fail-closed behaviour required
before a re-freeze with new hashes.

## 3. Governance and evidence-integrity audit (A–E)

Executed with read-only commands (git status/diff/log, SHA-256, file mtimes, and the read-only
ledger load). **No script that writes into the repository was executed.**

| # | audit | verdict | evidence |
|---|---|---|---|
| A | scope compliance | **PASS** | 81 v3-pinned files; **exactly 3** differ (the R1-authorized ones). The other two tracked modifications (`src/m1/attempt_ledger.py`, `src/m1/coordinator.py`, `src/m1/scenario.py`) are **pinned and unchanged since the v3 freeze** — pre-existing work, not R1. All 6 `permitted_files` present: 3 pinned+changed, 3 new/unpinned. **UNAUTHORIZED pinned-file changes: NONE.** The two later-workstream files (`scripts/stage3_freeze_v4.py`, `docs/M1_STAGE3_V4_DESIGN.md`) are from the separately-authorized V4 workstream, not an R1 violation |
| B | substrate repositories untouched | **PASS** | **Icarus** `C:/Users/user/fly-cognition`: `git status --short` empty, `git diff --stat` empty, HEAD `135a8d661acc59f6f2f487e1827c493d36dd18b1` (13 Nov 22:00). **ALS** `C:/Users/user/Artificial Learning System/artificial_cns`: `git status --short` empty, `git diff --stat` empty, HEAD `b9c6d3ddab88982078d6e48bee589cb9a0704477` (13 Nov 21:03). *(The ALS root is not a git repo; the repository is nested at `artificial_cns`.)* |
| C | V3 execution evidence immutable | **PASS** | all 9 files byte-identical, mtimes 11:31–18:29 UTC on 14 Nov — all **before** the R1 window (21:00+). `attempts.jsonl a4812d0760d728ad`, `PLAN.json e099ef331642cdfc`, `stage3_results_v2.json b262d268fa22bc7e`, `units.json 14f53f557f76142e`, plus the 5 `resume-twin-seed*.json` checkpoints. **Ledger: units 30, final 30.** Verdicts read from the existing analysis file: **M1 NOT QUALIFIED**; A/B/C/D `NOT_EVALUATED`; **E FAIL** (`resume_twins_recovered 0/5`, `restart_from_scratch_control_ok 5`); **E2E FAIL** (`primary_arm_ok 0/5`; comparison arms: als-only 5/5 COMPLETED, stateless 5/5 COMPLETED, icarus-only 5/5 GUARD_FIRED) |
| D | frozen artifacts unchanged | **PASS** | `results/m1_stage3`: pinned=4, mismatched=0, missing=0. `results/m1_stage3_v2`: pinned=4, mismatched=0, missing=0. `results/m1_stage3_v3`: pinned=81, mismatched=3 (the authorized ones), missing=0. v3 `preregistration.json` and `seed_manifest.json` **hash-match their pins exactly**. `v3 prereg[criteria] == v2 prereg[criteria]`, `[statistics]`, `[end_to_end]`, `[environment_fingerprint]` — all **True** |
| E | classify the two failures | **PASS** | see §2: exactly the two preflight tests, root cause exclusively the freeze-check detecting the three authorized changes. **Expected freeze-integrity failures, not implementation regressions** |

## 4. Finding (a) — the classification regression test was VACUOUS (found by R2, fixed)

**This was a genuine defect in the R1 test suite.** The classification tests exercised a local fake
class named `_LifecycleError` — **with a leading underscore**. The old rule was
`type(exc).__name__ == "LifecycleError"`, which does **not** match `_LifecycleError`, so the fake
could never observe the rule it was written to guard. The fake's own docstring claimed *"Same class
name as fly/api.py:50, so type-based matching would fire"* — **that claim was false**.

Empirically:

```
THE CLASS NAME ACTUALLY IS: '_LifecycleError'
type(exc).__name__ == "LifecycleError" ? False
with a class truly named LifecycleError:
   classify_exception(LifecycleError("initialize() from running")) = GUARD_FIRED
```

**The production defect was nonetheless real:** the substrate's actual class **is** named
`LifecycleError` (`fly/api.py:50`), raised at 7 sites, exactly one of which (`fly/api.py:399`) is a
guard event. The old rule therefore misclassified the genuine V3 restore fault in production — which
is what corrupted V3's guard-event count. The **fix was correct**; what was missing was a test able
to detect a regression to the old rule.

**Remediation applied:** `tests/test_m1_icarus_restore_lifecycle.py` now uses the **real**
`fly.api.LifecycleError` (already imported at line 45) in three new tests — the restore fault →
`FAILED`; a genuine guard message → `GUARD_FIRED`; the other four substrate lifecycle messages →
`FAILED`. The `_LifecycleError` fake's docstring now states plainly that it is deliberately **not**
the substrate's type, and why.

**Re-verification by mutation testing:**

| mutation | before the fix | after the fix |
|---|---|---|
| M1 — revert `restore()` to unconditional `initialize()` | 4 tests fail | 4 tests fail |
| M2 — revert `classify_exception` to the type-based rule | **0 tests fail** | **2 tests fail** |

**Consequence for the review:** the review's item 6 was **FAIL** for the classification fix as
first written. It is now PASS by the same mutation criterion.

## 5. Residual findings — OUTSIDE R1's authorized scope, requiring a separate decision

R1's authorized scope is narrow: *"(1) make `restore()` phase-aware … (2) correct exception
classification … (3) add regression tests"*. Both findings below are **different defects in the
same file** and were **not** silently repaired, because doing so would expand R1's scope without
authorization.

### 5.1 Finding A — `restore()` does not disarm an ARMED snapshot (LATENT)

`import_state` carries the learning state (`LearningController.from_dict`, `fly/api.py:213-220`),
but `restore()` only *arms* — it never *disarms*:

```
snapshot learning.armed = True
adapter learning_enabled=False -> restored learning.enabled = True   <-- not disarmed
adapter learning_enabled=True  -> restored learning.enabled = True
```

The implementer's docstring claims *"so a restore never leaves plasticity armed on a probe-only
adapter"*. That claim is **false for an armed snapshot**. The existing test only uses a snapshot
exported from a never-armed substrate, so it does not detect this.

**Reachability: latent.** In the V3/V4 E2E path both the checkpointed adapter and the fresh adapter
are created with `learning_enabled=True` (`default_factories().make_icarus` defaults to True), so
the arming is correct there. It becomes reachable only if a learning-enabled snapshot is restored
into a probe-only adapter. A one-line `else: substrate.learning.disarm()` would close it.

### 5.2 Finding B — the restored substrate loses `_pristine`, so its `reset()` raises and its `acquire()` footprint degenerates

`initialize()` sets `_pristine` (`fly/api.py:269`); `import_state` does not. Only the CREATED path
(which calls `initialize()`) recovers it.

**Independently confirmed by the parent** (fresh probe, real `fly.api`):

```
PATH 1 NORMAL     : _pristine is None: False
                     acquire -> n_edges=1  footprint=0f99aed32426007c
PATH 2 RESTORED   : _pristine is None: True
                     acquire -> n_edges=0  footprint=4f53cda18c2baa0c
sha256('[]') (the empty-edge hash) = 4f53cda18c2baa0c
DEGENERATE (restored footprint == empty-edge hash): True
reset() on a restored substrate: RAISES AssertionError
```

Mechanism: `acquire()` computes `pristine = self._pristine if self._pristine is not None else
self.matrix` (`fly/api.py:419`), so with `_pristine=None` the baseline becomes the *current* matrix,
the diff is empty, and the footprint hash degenerates to `sha256("[]")`.

**The true baseline is NOT recoverable from the exported state** — `export_state` records the
*current* (already-plasticized) matrix, not the pristine baseline. This is an Icarus-side
limitation; the Icarus repository is a read-only dependency and was not modified.

**Precise impact on V4 — established by tracing the runner, not assumed.** In the E2E arm
(`stage3_matrix_v2.py` ~1150-1180): a fresh adapter 1 runs the T1 acquisition and episode 1; the
checkpoint is taken; a fresh adapter 2 (`am2`) runs episode 2 restored from that checkpoint; and the
retrieval endpoint is read from **adapter 1** (`_retrieval_endpoint(guarded, …)`). Therefore:

- **The acceptance endpoints are unaffected.** `acquisition_ok_in_unit` (T1) and `retrieved`
  (`association_registered` + 41.5 Hz) are read from adapter 1, which has `_pristine`. The
  association imported from the snapshot also carries its **original** `footprint_sha256`, so the
  `association_registered` endpoint is intact.
- **Plasticity is genuinely applied on the restored substrate** — the weight matrix changes; only
  the *recorded* diff-vs-pristine degenerates.
- **What is corrupted is the recorded evidence of the post-restore acquisition**: the
  `association_id` and `footprint_sha256` in the learning record become the empty-footprint values,
  and the association is registered with 0 edges. The evidence would not faithfully describe the
  plasticity that actually occurred.
- **`reset()` is not reachable** — `grep -rn '\.reset()' src/m1/` returns nothing.

**Therefore:** Finding B does **not** invalidate V4's acceptance criteria, but V4's evidence would
carry a degraded footprint field on post-restore acquisitions. It should be either (a) remediated
under a new authorization before the V4 freeze, or (b) explicitly disclosed as a known limitation
in the V4 preregistration. **This is a decision for the owner, not an inference for the agent.**

## 6. What the reviewer could NOT verify

- **Whether the 10 affected units now complete.** No execution was run (correctly prohibited).
  Whether they pass requires V4 under a re-frozen package and a fresh authorization.
- **Full-suite behaviour with the real run-007 snapshot.** `tests/test_m1_real_icarus.py` is opt-in
  (`M1_REAL_TESTS=1`) and stayed skipped; `tests/test_icarus_real.py` exercises a separate
  `src/integration` adapter, not `src/m1/real_icarus.py`.
- **Whether `blank_trials` is correct.** It predates R1 (WP6-B, `ec136e1`), is outside R1's
  authorized scope, and is not covered by the 17 tests.
- **The R1 document's §8 claim** that "all file mtimes ≤ 20:29" — the execution files were
  confirmed byte-identical by hash, which is stronger, but every mtime claim was not audited.
- **The scientific validity of V4's re-execution design** — out of scope for R2.

## 7. Process findings

- **The independent auditor was killed twice by a provider HTTP 429 before reporting** (HTTP 429
  from the configured provider, on both the original dispatch and the re-dispatch). Its evidence
  was recovered from the transcript and the audit was then executed directly by the parent with
  read-only commands. **This is a governance caveat, not a substantive one** — the audit's content
  is evidenced above — but it does mean the governance audit was **not** performed by an
  independent party.
- **Read-only is not enforceable by instruction alone.** The first auditor, holding a read-only
  mandate, ran `scripts/stage3_v3_verdict_analysis.py`, which writes
  `results/m1_stage3_v3/v3_verdict_analysis.json`. That file is **outside** the `execution/`
  evidence directory and is **not** v3-pinned, so the immutable evidence is intact (confirmed
  byte-identical). The re-dispatch named the hazardous scripts explicitly.
- The R1 test file was edited by the parent **during** the independent review. The reviewer detected
  this, re-ran all probes and mutations against the current file, and preserved the original
  14-test version for the record — appropriate handling of a mid-review change.

## 7a. Governance caveats — RECORDED (owner direction, 15 November 2026)

The owner has directed that these two caveats be **recorded and carried forward**, and that they
do **not** justify another review cycle, because the V3 evidence has been confirmed intact.

### Caveat 1 — the independent governance auditor was interrupted by a provider HTTP 429

The governance audit (A–E in §3) was dispatched to an independent reviewer twice. On both
occasions the subagent was killed by the configured provider with `HTTP 429: Too Many Requests`
**before it emitted any verdict**. Its partial evidence was recovered from the transcript
(`deleg_2c356aba/task-1.log`), and the audit was then executed **directly by the parent** using
read-only commands — git status/diff/log, SHA-256, file mtimes, and the read-only ledger load — with
the results reproduced in §3.

- **Substantive status: complete and evidenced.** Every question A–E is answered above with
  tool output.
- **Independence status: NOT independent.** The governance audit was performed by the agent that
  produced the work under audit. This is a limitation on the *assurance*, not on the findings. The
  independent **code** verification (§2) was genuinely independent and stands on its own.
- **Consequence:** the governance audit should not be cited as independent assurance in any
  subsequent document.

### Caveat 2 — an accidental write into the V3 package directory during the "read-only" audit

The first auditor, holding a read-only mandate, executed `scripts/stage3_v3_verdict_analysis.py`.
That script **writes** `results/m1_stage3_v3/v3_verdict_analysis.json`.

- **What was affected:** one derived analysis file in the V3 **package** directory.
- **What was NOT affected:** the immutable V3 **execution evidence** in
  `results/m1_stage3_v3/execution/` — all 9 files byte-identical by hash, before and after, with
  mtimes 11:31–18:29 UTC on 14 Nov. The v3 `preregistration.json` and `seed_manifest.json` still
  hash-match their manifest pins exactly. The `v3_verdict_analysis.json` file is **not** a v3-pinned
  file and lies outside the `execution/` evidence directory.
- **Lesson recorded:** read-only is not enforceable by instruction alone. A reviewer must be told
  explicitly which scripts are known to write. The re-dispatch named
  `scripts/stage3_v3_verdict_analysis.py` and `scripts/stage3_freeze_v3.py` as prohibited.

### Caveat 3 — the V4 runner's CLI truncated its own JSON report (found and fixed during R3)

During the R3 freeze verification the V4 runner's `--preflight-only` output was truncated at 6000
characters, producing **invalid JSON**. The preflight itself had passed; only the report was
unparseable. Fixed by printing the full report. The fix changed the runner's hash, so the
freeze-check **correctly detected the drift** and the V4 preflight **failed closed** (rc=2,
109/110 checks, the single failure being exactly the changed runner's hash). The never-executed
stale package was then removed and the package **re-frozen with fresh hashes**. This is recorded
because it is direct evidence that the freeze discipline works: a one-line cosmetic change to a
pinned file invalidated the package and was caught automatically.

## 8. Verdict and next gate

**R2: PASS WITH FINDINGS.**

| gate | status |
|---|---|
| R1 source remediation | COMPLETE |
| R1 regression-test gap (found by R2, fixed, re-verified) | COMPLETE |
| R2 independent verification | **COMPLETE — PASS WITH FINDINGS** |
| Decision required: Findings A and B (outside R1 scope) | **OPEN — owner decision** |
| R3 corrected freeze infrastructure | COMPLETE (`scripts/stage3_freeze_v4.py`, dry-run verified: `freeze_check: OK`, 288 passed / 5 skipped, `execution_authorized: false`) |
| R3 formal V4 freeze with new hashes | PENDING — requires the §5 decision |
| V4 independent review | PENDING |
| Fresh execution authorization binding the new hashes | PENDING |
| V4 targeted execution (10 units) | PENDING — **not authorized** |

**M1 remains NOT QUALIFIED. SiR remains Level 1.**
