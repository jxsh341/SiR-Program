# M1 Stage 3 V4 — Execution Report

**Date:** 15 November 2026
**Protocol:** `M1-STAGE3-V4` v4.0.0 — Targeted E2E Restore Validation
**Authorization:** `authorization/v4_execution_authorization_2026-11-15.json`
**Runner:** `src/m1/stage3_matrix_v4.py`
**Verdict derivation:** `scripts/stage3_v4_verdict_analysis.py` (read-only, pinned)

---

## 1. What was executed

Exactly the **ten** authorized units, under the frozen package, with a fresh hash-bound
authorization. The runner reported `stage: executed`, `rc 0`.

| family | units | status |
|---|---:|---|
| `e2e` (primary) | 5 | 5 × FAILED (see §3 — the gate, not the restore) |
| `e2e-icarus-only` (comparison) | 5 | 4 × COMPLETED, 1 × FAILED |

`status_counts`: {"FAILED": 6, "COMPLETED": 4}

The live PLAN contained **exactly** the ten authorized unit IDs — 5 `e2e-seed200…204` and
5 `e2e-icarus-only-seed200…204`. **No carry-forward unit and no resume-twin unit was executed.**
The 15 carried-forward V3 units remain cited by hash; the 5 resume-twin dispositions remain
EXCLUDED and visible.

## 2. THE HEADLINE RESULT: the restore defect is resolved

| probe | result |
|---|---|
| `GUARD_FIRED` occurrences in the ledger | **0** |
| `stability guard fired` occurrences | **0** |
| `LifecycleError` occurrences | **0** |
| `initialize() from running` occurrences | **0** |
| `ModuleNotFoundError` occurrences | **0** |
| units with any recorded error | **0** |
| max spike count per unit | 21855–22448 (guard budget 150000) |

**In V3, all ten of these units died with `LifecycleError: initialize() from running`, recorded as
`GUARD_FIRED`. In V4 every one of them ran to a clean terminal state.** The phase-aware restore
works against the real substrate, and the message-based classifier correctly reported **no guard
event at all** — because none occurred.

## 3. THE VERDICT (derived from the endpoints block, NOT the unit status)

**The primary arm's unit status is not a verdict on the restore question.** The frozen `e2e`
acceptance gate includes `plan_changed_after_perturbation`, which is read from the restored episode
that runs **without** `perturb=True` (`stage3_matrix_v2.py:1169` vs `:817`/`:824`), so it is always
`False` and the gate is unsatisfiable by construction. This is a **pre-existing defect in the
frozen V3 machinery**, was introduced by **nothing** in R1, and was **not repaired** — the frozen
acceptance criteria are carried forward unchanged. It was invisible in V3 because all five `e2e`
units terminated `GUARD_FIRED` before the endpoints block was reached.

The restore verdict therefore comes from the five restore-relevant endpoints:

| unit | status | complete | boundary_resumed_complete | retrieved | acquisition_ok | journal_chain_valid | **restore satisfied** | readout |
|---|---|---|---|---|---|---|---|---|
| `e2e-seed200` | FAILED | ✗ | ✗ | ✓ | ✓ | ✓ | **✗** | 85.0 Hz |
| `e2e-seed201` | FAILED | ✓ | ✓ | ✓ | ✓ | ✓ | **✓** | 84.0 Hz |
| `e2e-seed202` | FAILED | ✗ | ✗ | ✓ | ✓ | ✓ | **✗** | 91.0 Hz |
| `e2e-seed203` | FAILED | ✗ | ✗ | ✓ | ✓ | ✓ | **✗** | 80.0 Hz |
| `e2e-seed204` | FAILED | ✗ | ✗ | ✓ | ✓ | ✓ | **✗** | 84.0 Hz |

**Primary arm: 1/5 units satisfied the full restore-relevant endpoint set.** The other four DID
restore successfully (`retrieved`, `acquisition_ok_in_unit`, `journal_chain_valid` all true, with a
real non-degenerate footprint and a 80–91 Hz retrieval) but their **restored episode did not reach
the objective** — the coordinator emitted `report_failure`. That is a **behavioural outcome of the
agent**, not an integration fault.

Comparison arm (`e2e-icarus-only`): 4/5 COMPLETED — meaning the comparison arm correctly did **not**
complete the integrated run, which is its required behaviour. `e2e-icarus-only-seed201` is the
mirror image of `e2e-seed201`: it *did* complete the objective (5/5 restore endpoints), and because
a comparison arm must not complete, it is recorded FAILED.

## 4. The honest verdict

**The specific E2E adapter defect is RESOLVED.** In all ten units the restore path brought the
substrate to RUNNING without an illegal initialization transition, the acquired cue was retrieved
above the frozen 41.5 Hz threshold **with a registered association** in every single unit, the
in-unit acquisition met its frozen acceptance in every unit, and the journal chain validated in
every unit.

**But the V4 question — "can the integrated system restore its running cognitive state and continue
the task" — is answered NEGATIVELY for the primary arm: 1/5.** The restore works; the *continued
task* generally does not, because the coordinator reports failure instead of completing the
objective in 4 of 5 seeds.

**M1 REMAINS NOT QUALIFIED. SiR REMAINS Level 1.**

## 5. What V4 still cannot establish (unchanged from the preregistration)

- **Criterion E (continuity) is NOT re-established.** The resume twins were not re-run. V3's E FAIL
  stands. The verified stronger reason: the recorded V3 resume-twin failure was
  `restore_error: "ModuleNotFoundError: No module named 'fly'"` in **all five** units — the resume
  child process could not import the Icarus repository **at all**. That is an import-path/environment
  fault, **not** a lifecycle error, so the R1 restore fix could never have repaired E. **Criterion E
  is a separate, still-open defect** requiring its own investigation and authorization.
- **Criteria A–D rest on the immutable V2 evidence** (A PASS, B FAIL, C FAIL, D PASS) and were not
  re-measured.
- **V4 cannot qualify M1 on its own.** It is a targeted validation of one integration defect.

## 6. The two known limitations, still carried

- **A — `restore()` does not disarm an armed snapshot.** Not exercised here (both adapters are
  `learning_enabled=True`). Latent.
- **B — the restored substrate loses `_pristine`,** so a post-restore acquisition's recorded
  footprint degenerates to the empty-edge hash `4f53cda18c2baa0c`. In this run the T1 acquisition
  footprint was **real and non-degenerate** (`43313db60de5c3fa…` for seed200), confirming the
  limitation does not affect the acceptance endpoints.

## 7. Evidence integrity

- **Ledger:** 10 units, **10 final**, validates cleanly.
- **Provenance:** every `attempt_begin` binds the authorized `protocol_sha256`,
  `seed_manifest_sha256` and `runner_sha256` — all **identical** to the authorization record.
- **V3 execution evidence: byte-identical** to its pre-V4 hashes (`attempts.jsonl`, `PLAN.json`,
  `stage3_results_v2.json`, `units.json`). The V3 package was never touched.
- **V3 citations inside the V4 seed manifest: all still match.**
- **Freeze-check after execution: 0 mismatches.**

## 8. The next milestone

Three findings now stand, in order of priority:

1. **Criterion E remains open and is a DIFFERENT defect** — an import-path fault in the resume
   child (`No module named 'fly'`), not a lifecycle fault. It needs its own investigation; the R1
   restore fix could not have touched it.
2. **The frozen e2e acceptance gate is structurally unsatisfiable** (`plan_changed_after_perturbation`
   is always False). Any future E2E verdict derived from the unit status will be wrong. This is a
   protocol defect to fix in a future version, not by weakening a criterion after the fact.
3. **The restore works but the task is usually not completed** — 4/5 primary seeds ended in
   `report_failure`. That is now the live scientific question about the cognitive system, and it is
   answerable with the machinery now in place.

**M1 remains NOT QUALIFIED. SiR remains Level 1.**
