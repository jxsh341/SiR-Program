# M1 Stage 3 — R3 Freeze Review

**Date:** 15 November 2026
**Subject:** the M1 Stage 3 V4 — Targeted E2E Restore Validation package freeze
**Owner direction:** R3 freeze, then V4 consolidated independent review, then fresh execution
authorization, then the ten-unit execution. No reopening of settled decisions absent a material
defect that makes execution unsafe or invalid.

---

## 1. What was frozen

A new, separately frozen package: **`results/m1_stage3_v4/`** — *M1 Stage 3 V4, Targeted E2E
Restore Validation*, protocol `M1-STAGE3-V4` version `4.0.0`.

| component | file |
|---|---|
| preregistration | `results/m1_stage3_v4/preregistration.json` |
| seed manifest | `results/m1_stage3_v4/seed_manifest.json` |
| validation report | `results/m1_stage3_v4/validation_report.json` |
| frozen manifest | `results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json` |

**The authoritative SHA-256 values are the ones recorded in**
`results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json` → `pinned_file_sha256`. They are deliberately
**not duplicated here**: this document is itself a pinned file, so transcribing the hashes into it
would make the document's own hash depend on the manifest's, and every re-freeze would invalidate
it. Read the hashes from the manifest — there is exactly one source of truth.

To verify the package identity directly:

```
python -c "import json,hashlib;from pathlib import Path;m=json.load(open('results/m1_stage3_v4/FROZEN_PROTOCOL_MANIFEST.json'));bad=[f for f,e in m['pinned_file_sha256'].items() if hashlib.sha256(Path(f).read_bytes()).hexdigest()!=e];print('mismatches:',bad);print('execution_authorized:',m['authorization']['execution_authorized'])"
```

**72 pinned files.** Freeze-check: **OK** (0 mismatches on re-verification).
`execution_authorized: false`. `gate2_execution_authorized: false`.

## 2. Review 1 — the four R3 freeze checks

### 2.1 The freeze script's test-count assertion

The V3 freezer hard-coded `"271 passed, 5 skipped"`, which the R1 remediation and the R2
regression-test additions made false. `scripts/stage3_freeze_v4.py` does **not** assert a literal:
it **derives** the counts from the actual run and fails closed if the suite has any failure.

| | V3 freezer | V4 freezer |
|---|---|---|
| test-count source | hard-coded literal `"271 passed, 5 skipped"` | **derived from the actual run** |
| on a changed suite | silently stale | fails closed on any failure |
| recorded | — | `304 passed, 5 skipped` (freeze scope), `301 passed, 5 skipped` (full suite, 2 expected freeze-integrity failures) |

The literal is no longer a maintenance trap that must be hand-edited on every source change.

### 2.2 The corrected R1 implementation is re-frozen

The package pins the remediated sources with **fresh hashes**: `src/m1/real_icarus.py`,
`src/m1/stage3_matrix.py`, plus every file in `src/m1/`, `tests/`, the V4 documents, and the
authorization records. The v3 pinned-file mismatch set remains **exactly the three R1-authorized
files**, so the v3 freeze-check still reports precisely the authorized change and nothing else.

The V4 **execution path** is new: `src/m1/stage3_matrix_v4.py` imports the frozen v3 machinery
(`src/m1/stage3_matrix_v2.py`, itself v3-pinned and byte-identical to its frozen hash) and adds
only what differs — the ten-unit scope, the V4 preflight, and the V4 authorization contract. The
unit runners are reused unchanged: V4 varies the **software fix**, not the protocol. 16 new
runner tests (`tests/test_m1_stage3_v4_runner.py`) cover the scope and the authorization gates.

### 2.3 New package identity and V3 evidence preservation

| check | result |
|---|---|
| manifest record | `FROZEN_PROTOCOL_MANIFEST_V4` |
| protocol id / version | `M1-STAGE3-V4` / `4.0.0` |
| pinned files re-verified after freeze | **0 mismatches** |
| v3 execution evidence (`attempts.jsonl`, `PLAN.json`, `stage3_results_v2.json`, `units.json`) | **byte-identical** to their pre-R3 hashes |
| v3 execution dir file count | 9 (unchanged) |
| v3 ledger | 30 units, 30 final |
| v1 package / v2 package | immutable (all pinned files hash-match) |
| v3 `preregistration.json` / `seed_manifest.json` | hash-match their manifest pins exactly |
| v4 `execution/` directory | **does not exist** — the package has never been executed |

### 2.4 The known limitations are carried forward

Both R2 findings are in the frozen preregistration under
`scope.evidence_classes.known_limitations_carried_into_v4` (2 entries), and the V4 preflight
verifies their presence (`known_limitations_carried` check — **PASS**):

- **B — the restored substrate loses `_pristine`.** The post-restore acquisition's recorded
  footprint degenerates to the empty-edge hash `4f53cda18c2baa0c`. It does **not** affect V4's
  acceptance endpoints (those read adapter 1, which retains `_pristine`); it does affect the
  fidelity of the post-restore footprint evidence. **Not silently treated as resolved.**
- **A — `restore()` does not disarm an armed snapshot.** Latent in the V4 path (both adapters are
  `learning_enabled=True`). **Not silently treated as resolved.**

The V4 authorization contract additionally requires the executing party to acknowledge both
(`scope.known_limitations_acknowledged` must be `true`).

## 3. The V4 package's own preflight — 110/110 checks pass

Run read-only against the frozen package: `python src/m1/stage3_matrix_v4.py --preflight-only` →
`rc 0`, `ok true`, **110/110 checks pass**. Scope checks confirmed individually:

`v4_unit_count_10` · `constructed_units_equal_preregistered_new_units` · `v4_families_exactly_two`
· `no_carry_forward_family_re_executed` · `resume_twin_not_re_executed` ·
`carry_forward_count_15` · `preserved_exclusions_5` · `known_limitations_carried` ·
`frozen_authorization_false` · `v3_citations_match_known_baseline` ·
`criteria_identical_to_frozen_v3` · `statistics_identical_to_frozen_v3` ·
`v1_package_immutable` · `v2_package_immutable` · `v3_execution_evidence_untouched`

**The package refuses to execute.** `python src/m1/stage3_matrix_v4.py` with no authorization →
`stage: not_authorized`, `rc 3`, and **no `execution/` directory is created**.

## 4. An incident during this freeze — recorded, because it is evidence the discipline works

The V4 runner's CLI truncated its own `--preflight-only` JSON report at 6000 characters, producing
**invalid JSON**. (The preflight had passed; only the report was unparseable.) The fix changed
the runner's hash, and the freeze system responded exactly as required:

1. the freeze-check **detected** the changed pinned file (`src/m1/stage3_matrix_v4.py`);
2. the V4 preflight **failed closed** — `rc 2`, 109/110 checks, the single failure being exactly
   that file's hash;
3. the re-freeze **refused to overwrite** the existing package (`exist_ok=False`);
4. the stale package was removed after verifying it contained **no `execution/` directory** — it
   had never been executed, so no evidence was destroyed;
5. the package was **re-frozen with fresh hashes** and the preflight now passes 110/110.

A one-line cosmetic change to a pinned file invalidated the package and was caught automatically,
before any execution could occur.

## 5. What is explicitly NOT done at this gate

- **No execution.** The V4 package has no execution directory and `execution_authorized` is `false`
  in both the manifest and the preregistration.
- **No authorization record has been created.** That is a separate step, after the V4 consolidated
  independent review.
- **No V3 evidence was touched.** The v3 execution evidence, the v1 and v2 packages, and the v3
  preregistration/seed manifest are unchanged.
- **No scope expansion.** R2 findings A and B were carried forward, not repaired.

## 5a. V4 consolidated review findings — F1 and F2 addressed before authorization

The V4 consolidated independent review returned **PASS WITH FINDINGS** with two findings that must
be resolved before an execution authorization is issued. Both are addressed here; neither was
ignored.

### F1 (MAJOR, interpretability) — the frozen `e2e` acceptance gate is unsatisfiable by construction

**Independently confirmed by AST analysis.** In the frozen machinery
(`src/m1/stage3_matrix_v2.py`, v3-pinned and byte-identical to its frozen hash):

- `pre_plan` / `post_plan` are initialised to `None` (`:803-804`) and are assigned **only** inside
  `if perturb and ...` (`:817`) and `if perturbed and ...` (`:824`);
- the `e2e` arm's **second** episode — the restored one, `restore_from=ckpt` (`:1169`) — invokes
  `_run_episode` **without** `perturb=True` (it defaults to `False`);
- therefore `score["plan_changed"]` is always `False` there, so
  `endpoints["plan_changed_after_perturbation"]` is **always `False`** (`:1185`);
- the `e2e` gate is `all(endpoints[k])` over seven keys including that one (`:1194-1197`).

**Consequence: the `e2e` arm cannot record COMPLETED, whatever the restore fix does.**

**Why it was invisible in V3:** all five V3 `e2e` units terminated `GUARD_FIRED` before the
endpoints block was reached — `units.json` records no `endpoints` key on any of them. The gate was
never exercised. It becomes observable only now that the restore fix lets the units proceed.

**It is NOT introduced by the R1 remediation and it is NOT repaired.** The frozen acceptance
criteria are carried forward **UNCHANGED**; altering the gate would be a protocol change requiring
its own preregistration and review, and the owner has directed that Findings A and B be carried
forward rather than repaired. The same applies here.

**How the result is made interpretable (not misreadable):**

1. The structural gate is documented in the frozen preregistration, under
   `scope.evidence_classes.known_limitations_carried_into_v4`, and in the design document §3.5a.
2. `scripts/stage3_v4_verdict_analysis.py` — a **read-only**, **pinned** verdict derivation — reads
   the recorded `endpoints` block and derives the restore verdict from the five restore-relevant
   endpoints: `complete`, `boundary_resumed_complete`, `retrieved`, `acquisition_ok_in_unit`,
   `journal_chain_valid`. These are exactly the endpoints that bear on the restore question.
3. That script's output **always** states the structural gate, so a report showing five `FAILED`
   primary units cannot be misread as a failed restore. This is enforced by a test
   (`tests/test_m1_stage3_v4_verdict.py`), including one that asserts a `FAILED` unit with
   satisfied restore endpoints is reported as `restore_path_satisfied`.

**Stated plainly for the record: if all five primary units record `FAILED`, that does NOT mean the
restore failed — it means the frozen gate was unsatisfiable.** The restore verdict is the
endpoints block.

### F2 (MAJOR, governance) — no V4 verdict-analysis script was pinned

**Addressed.** `scripts/stage3_v4_verdict_analysis.py` is now pinned in the V4 manifest, together
with its test `tests/test_m1_stage3_v4_verdict.py`. The verdict cannot be derived by an unpinned
ad-hoc script, and the structural-gate caveat travels with the package.

### A verified scientific correction to the "V4 cannot reverse E" statement

The review established, and the parent confirmed directly against the immutable evidence, that the
recorded V3 resume-twin failure was:

```
restore_error: "ModuleNotFoundError: No module named 'fly'"     (all five units)
```

The resume child process could not import the Icarus repository **at all** — an **import-path /
environment fault, not a lifecycle error**. The R1 phase-aware restore fix therefore could **not**
have repaired criterion E even had the twins been re-run. The preregistration and the design
document now state this verified stronger reason: **criterion E is a separate, still-open defect
requiring its own investigation and authorization.** V4 neither touches it nor claims to.

## 5b. Two execution-attempt incidents — recorded, no evidence was produced

Both occurred **before any unit ran**, both produced **no evidence**, and both were fixed by
re-freezing with fresh hashes and issuing a fresh authorization (the authorization binds the
freeze's hashes, so any change to a pinned file invalidates it by design).

**Incident 1 — the V4 runner's package import path was wrong.** The runner inserted `src/` on
`sys.path` and imported `from m1 import stage3_matrix_v2`. The frozen V3 machinery uses
package-relative imports — `from ..core import GraphData` in `src/m1/real_als.py` — which resolve
to `src.core` only when the package root is `src`. Importing as `m1` raised
`ImportError: attempted relative import beyond top-level package` at substrate construction.
The v3 freeze's own gate2 command is `python -m src.m1.stage3_matrix_v2` for exactly this reason;
the V4 runner must follow the same convention. **Fixed:** the runner now imports `src.m1`, with
the reason documented in the file. The failure left an **empty** `execution/` directory (0 files)
which was removed after verifying it held no evidence.

**Incident 2 — the freeze pinned the V4 execution authorization.** The freezer pinned
`authorization/*.json`, which included the V4 execution authorization — the very record that
*binds* the freeze's hashes and therefore necessarily post-dates the freeze. Writing the grant
changed a pinned file, so the freeze-check failed and the package became un-executable. **Fixed:**
the freezer now pins the authorization *inputs* (the R1/R3 records) and explicitly excludes
`v4_execution_authorization*`. This mirrors the v3 package, where the execution authorization
lives outside the frozen package.

Both incidents are direct evidence that the fail-closed discipline works: each change to a pinned
file was detected automatically, before any unit executed, and each required a fresh freeze and a
fresh authorization rather than a substitution.

## 6. R3 verdict

**PASS.** The package is frozen, internally consistent, hash-verified, preflight-clean, and
refuses to execute without a hash-bound authorization. It is ready for the V4 consolidated
independent review.

**M1 remains NOT QUALIFIED. SiR remains Level 1.**
