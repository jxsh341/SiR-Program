# M1 Stage 3 V4 — Targeted E2E Restore Validation (design)

**Date:** 14 November 2026
**Status:** DESIGN PROPOSAL — not frozen, not authorized, not executed.
**Supersedes:** nothing. V3 remains COMPLETE and its evidence immutable; V4 is a **separate
experiment**, not a continuation of V3.

---

## 1. Why V4 exists

The V3 execution completed all 30 authorized units. Ten of them — families `e2e` and
`e2e-icarus-only`, seeds 200–204 — were recorded `GUARD_FIRED` with the error
`LifecycleError: initialize() from running`.

That label was itself a second defect: `classify_exception` mapped **any** `LifecycleError` to
`GUARD_FIRED`, when only the stability guard (`stability guard fired: ...`) is a guard event. The
spike guard never fired. The true cause was an integration fault in
`src/m1/real_icarus.py::restore()`, which called `initialize()` on a substrate whose phase had
already been restored to RUNNING — an illegal transition under the Icarus lifecycle contract.

Both defects are remediated (R1) and independently verified (R2). V4's question is narrow and
falsifiable:

> **Can the integrated system restore its running cognitive state and continue the task without
> changing the resulting behaviour or violating subsystem lifecycle constraints?**

## 2. Why V4 must be a separate experiment, not a V3 re-run

Three frozen mechanisms make "re-run 10 of 30 in place" impossible, and each one is a deliberate
safety property rather than an inconvenience:

| mechanism | consequence |
|---|---|
| `GUARD_FIRED` is a **FINAL** status; the runner skips final-status units (`if st in FINAL_STATUSES: continue` — "no duplicate acquisition") | the affected units cannot be re-executed in the V3 ledger |
| the scope is bound to **exactly 30 units** (`build_units_v3` fails closed unless the constructed set equals the frozen `carried_units`; preflight asserts `carried_30_units`) | a 10-unit scope is rejected outright |
| `V3_OUTDIR` is pinned to `results/m1_stage3_v3` | re-running would write into the immutable evidence directory |

V4 therefore gets its own package: its own preregistration, seed manifest, validation report,
manifest, execution directory, freeze and authorization. V3's evidence is never rewritten.

## 3. Evidence classes

The preregistration distinguishes four classes explicitly, as the independent review required.

### 3.1 Newly acquired V4 evidence — 10 units

| family | units | rationale |
|---|---|---|
| `e2e` | `e2e-seed200` … `e2e-seed204` | the primary integrated E2E arm; its units were invalidated by the restore defect |
| `e2e-icarus-only` | `e2e-icarus-only-seed200` … `e2e-icarus-only-seed204` | the Icarus-only comparison arm; likewise invalidated |

These are the **only** new experimental evidence V4 produces. Fresh adapter per unit, the frozen
seed allocations reused verbatim (seeds are not re-drawn — V4 varies the *software fix*, not the
experimental conditions), and the frozen acceptance criteria, statistics, guard and thresholds
unchanged.

### 3.2 Carried-forward V3 evidence — 15 units

| family | units | treatment |
|---|---|---|
| `e2e-als-only` | 5 | COMPLETED in V3; cited by hash; **not** re-executed |
| `e2e-stateless` | 5 | COMPLETED in V3; cited by hash; **not** re-executed |
| `restart-from-scratch` | 5 | COMPLETED in V3 (`control_ok`); cited by hash; **not** re-executed |

Carry-forward is by **hash-verified citation** of the immutable V3 evidence files
(`attempts.jsonl`, `units.json`, `stage3_results_v2.json`, `PLAN.json`), whose SHA256 values are
recorded in the V4 manifest and re-verified at every freeze. No re-acquisition, no re-derivation, no
re-interpretation.

### 3.3 Previously excluded units — 5 units

The five `resume-twin-seed200…204` units remain **EXCLUDED** with the recorded reason
`recovery_not_established`. V4 does not re-run them and does not treat them as a pass. They stay
visible in every V4 report.

### 3.4 What V4 cannot establish

This is the section that protects the scientific record:

- **Criterion E (continuity) is not established by V4.** The resume twins are not re-run. V3's
  E FAIL therefore stands: 0/5 twins recovered, while 5/5 restart-from-scratch controls correctly
  failed to recover. A successful V4 restore does **not** reverse it.

  **Verified stronger reason** (established by the V4 consolidated review and confirmed against
  the immutable evidence): the recorded V3 resume-twin failure was
  `restore_error: "ModuleNotFoundError: No module named 'fly'"` in **all five** units
  (`results/m1_stage3_v3/execution/attempts.jsonl`). The resume child process could not import the
  Icarus repository **at all** — an import-path/environment fault, **not** a lifecycle error. The
  R1 phase-aware restore fix therefore could **not** have repaired E even had the twins been
  re-run. Criterion E is a **separate, still-open defect** requiring its own investigation and
  authorization. V4 neither touches it nor claims to.
- **Criteria A–D are not re-measured.** They rest on the immutable V2 evidence (A PASS, B FAIL,
  C FAIL, D PASS) and are untouched by V3 and V4.
- **V4 cannot qualify M1 on its own.** It is a targeted validation of one integration defect.
  Even a fully successful V4 leaves **M1 NOT QUALIFIED** and SiR at **Level 1**, because E and E2E
  must each satisfy their own frozen acceptance requirements, and E's resume requirement remains
  unsatisfied.

### 3.5 Known limitation carried into V4 — the restored substrate's footprint

R2 established (`docs/M1_STAGE3_V4_R2_VERIFICATION_REPORT.md` §5.2) that a substrate restored via
`FlySubstrate.import_state` has no `_pristine` baseline (`fly/api.py:269` sets it in
`initialize()`; `import_state` does not). `acquire()` then computes its footprint against the
*current* matrix (`fly/api.py:419`), so the recorded footprint degenerates to the empty-edge hash
`sha256("[]") = 4f53cda18c2baa0c`, and `reset()` raises `AssertionError`.

**This does not affect V4's acceptance endpoints** — they are read from adapter 1 (the T1
acquisition and the retrieval endpoint), which retains `_pristine`, and the association imported
from the snapshot carries its original footprint. Plasticity is genuinely applied on the restored
substrate; only the *recorded* diff-vs-pristine degenerates.

**What it does affect:** the `association_id` and `footprint_sha256` recorded for a **post-restore**
acquisition would be the empty-footprint values — evidence that does not faithfully describe the
plasticity that occurred. This must be either remediated under a new authorization before the V4
freeze, or **explicitly disclosed** in the V4 preregistration as a known limitation of the
post-restore evidence. **This is an open owner decision (§5 of the R2 report).**

`reset()` is not reachable from the `src/m1` path (`grep -rn '\.reset()' src/m1/` returns
nothing), so that symptom is latent.

### 3.5a Structural gate caveat — the `e2e` arm cannot record COMPLETED (V4 review finding F1)

The V4 consolidated independent review raised a finding that was verified by AST analysis of the
frozen machinery and is recorded here as a **known, pre-existing, unrepaired** property of the
protocol.

**The mechanism.** The frozen V3 machinery (`src/m1/stage3_matrix_v2.py`, v3-pinned and
byte-identical to its frozen hash) computes the `e2e` arm's acceptance as `all(endpoints[k])` over
seven keys, one of which is `plan_changed_after_perturbation`. That key is read from the **second**
episode — the restored one — which `run_task_unit_v2` invokes **without** `perturb=True`
(`stage3_matrix_v2.py:1169`). `pre_plan`/`post_plan` are initialised to `None` (`:803-804`) and are
only assigned inside `if perturb and ...` (`:817`) and `if perturbed and ...` (`:824`). Therefore
`score["plan_changed"]` is always `False` in the restored episode, and
`endpoints["plan_changed_after_perturbation"]` is **always `False`**. The `e2e` arm's `all()` gate
(`:1194-1197`) therefore **cannot be satisfied**, whatever the restore fix does.

**Why it was invisible in V3.** All five V3 `e2e` units terminated `GUARD_FIRED` before the
endpoints block was ever reached (`units.json` shows no `endpoints` key on any of them). The gate
was simply never exercised. It becomes observable only now that the restore fix lets the units
proceed past the restore boundary.

**It is NOT introduced by the R1 remediation and it is NOT repaired here.** The frozen protocol and
its acceptance criteria are carried forward **UNCHANGED**; altering the gate would be a protocol
change requiring its own preregistration and review, and the owner has directed that Findings A
and B be carried forward rather than repaired. The same applies here.

**What this means for interpretation — and why the verdict is derived from the endpoints block.**

The primary arm's **unit status** is therefore not a verdict on the restore question. The verdict
must be derived from the recorded **restore-relevant endpoints**:

| endpoint | bears on the restore question because |
|---|---|
| `complete` | the restored episode reached the objective |
| `boundary_resumed_complete` | the restored episode completed **without** repeating an already-completed action |
| `retrieved` | the acquired cue was retrieved above the frozen 41.5 Hz threshold **with a registered association** |
| `acquisition_ok_in_unit` | the in-unit T1 acquisition met its frozen acceptance |
| `journal_chain_valid` | the evidence chain is intact |

These are exactly the endpoints that bear on *"can the integrated system restore its running
cognitive state and continue the task without changing the resulting behaviour or violating
subsystem lifecycle constraints?"* — so **V4 remains answerable**, but only by endpoint-level
derivation.

`scripts/stage3_v4_verdict_analysis.py` performs that derivation, is **read-only**, and is pinned
in the V4 manifest (review finding F2). It reports the structural caveat explicitly in its output,
so the result cannot be misread as a failed restore.

**A consequence that is stated plainly: if all five primary units record `FAILED`, that does NOT
mean the restore failed.** It means the frozen gate was unsatisfiable. The restore verdict is the
endpoints block. This must be stated in every V4 report.

### 3.6 Known limitation carried into V4 — restore does not disarm an armed snapshot

R2 also established (§5.1) that `restore()` only *arms* learning; it never *disarms* it. A
snapshot exported from an armed substrate therefore comes back armed even into a probe-only
adapter (`learning_enabled=False`), contradicting the adapter docstring.

**Not reachable in the V4 E2E path:** both the checkpointed adapter and the fresh adapter are
created with `learning_enabled=True` (`default_factories().make_icarus` defaults to True), so the
arming is correct there. It is latent and becomes reachable only if a learning-enabled snapshot is
restored into a probe-only adapter.

## 4. What a successful V4 would and would not mean

| outcome | interpretation |
|---|---|
| all 10 units COMPLETE with the frozen E2E acceptance satisfied | the restore defect is resolved; the E2E criterion can be evaluated on newly acquired evidence. **M1 still NOT QUALIFIED** (E remains FAIL, A–D rest on V2). |
| some units FAILED with a non-guard lifecycle error | a second integration defect exists; it is now correctly reported as FAILED rather than mislabelled as a guard event |
| any unit GUARD_FIRED | the spike stability guard fired — an absolute precedence-1 condition; reported with spike counts, never overridden |

## 5. Freeze infrastructure corrections (R3)

The V3 freezer could not be reused as-is. `scripts/stage3_freeze_v4.py` corrects five things:

1. **Freezes into a fresh directory** (`results/m1_stage3_v4`). The V3 freezer asserts "no
   execution dir may exist at freeze" and refuses to overwrite — correct for a first freeze,
   incompatible with a completed V3 whose evidence must stay put.
2. **The test-count assertion is derived, not hard-coded.** The V3 freezer pins `"271 passed, 5
   skipped"`, which the R1 remediation's 14 new tests invalidate. V4 records the *actual* counts
   and refuses if the suite has any failure, instead of demanding a hand-edited literal.
3. **Authorized-change awareness.** The freeze-check compares the working tree against the V3
   manifest and requires the mismatch set to be **exactly** the three R1-authorized files. Any
   other modification fails the freeze closed — unauthorized drift cannot be frozen in.
4. **V3 immutability is verified, not assumed.** Every V3 execution-evidence file is hashed and
   compared to a recorded baseline, and every v1/v2/v3 manifest pin is re-verified.
5. **The preregistration distinguishes the four evidence classes** (§3), including an explicit
   "what V4 cannot establish" clause.

## 6. Sequence

| step | status |
|---|---|
| R1 source remediation | COMPLETE (`docs/M1_STAGE3_V3_R1_RESTORE_REMEDIATION.md`) |
| R1 regression-test gap (found by R2, fixed, re-verified) | COMPLETE — §9a of the R1 document |
| R2 independent verification | IN PROGRESS — independent code verification and governance audit re-dispatched after a provider rate-limit (HTTP 429) killed the first auditor before it reported |
| R3 corrected freeze infrastructure | this document + `scripts/stage3_freeze_v4.py` (dry-run verified) |
| V4 freeze with new hashes | PENDING — requires R2 PASS |
| V4 independent review | PENDING |
| Fresh execution authorization binding the new hashes | PENDING |
| Ten-unit targeted execution | PENDING — **not authorized** |

## 7. Standing constraints

- M1 remains **NOT QUALIFIED**. SiR remains **Level 1**.
- No execution is authorized by this document.
- V3's execution evidence is immutable; V1 and V2 remain immutable.
- The ALS and Icarus repositories are read-only dependencies, never modified.
- The frozen acceptance criteria, statistics, guard (150,000 spikes) and threshold (41.5 Hz,
  readout 10331) are carried forward unchanged.
- The freeze script **derives** the test counts at freeze time rather than asserting a hard-coded
  number, so the R2 regression-test additions do not invalidate it. At the last full-suite
  measurement: **301 passed, 5 skipped, 2 failed** — the two failures being the expected v3
  freeze-integrity checks against the three authorized source changes, not implementation
  regressions.
