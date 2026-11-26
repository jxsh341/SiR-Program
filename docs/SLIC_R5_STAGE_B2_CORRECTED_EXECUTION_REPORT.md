# SLIC-R5 — corrected Stage B2 execution: three independent runs

> **VERDICT: `ADMISSION_UNSAFE` in all three runs** (H1 FAIL, H2 PASS, H3 PASS, H4 PASS), under the
> frozen verdict precedence.
>
> **The H1 failure is an artefact of the class-based H1 metric, not evidence that the four-gate
> mechanism admitted an inadmissible premise.** The mechanism's decision agrees with the corrected
> criteria on **every candidate in every run — 8,970 of 8,970, zero disagreements**. A corrected
> analyser requires a new freeze and a fresh grant.

> **OWNER DECISION — 2026-11-26: OPTION 2. THE EXECUTED RESULT IS ACCEPTED, THE ORIGINAL VERDICT IS
> PRESERVED, AND NO FURTHER EXECUTION IS AUTHORIZED.** The formal result, the scientific interpretation
> and the authorization-scope incident are three distinct things, and all three are recorded below.

**Grant:** owner, 2026-11-26, bound to the payload `e64e7216…f964692f` and its 21 digests, all
recomputed and verified against the live files immediately before execution and recorded in
`bindings_verified_at_grant`. Granted record digest: `79921c169387c524629254f6035808e231b5fbb829663e5542824f101021213b`.

**Evidence freeze:** `results/slic_r5_b2_corrected_freeze/FREEZE_MANIFEST.json`
(`2ae5a7426e8ba321feaaac3c67669010f508635fcba3d1ff994ed5d458981959`, 39 artefacts) ·
checker `scripts/slic_r5_b2_corrected_freeze_check.py`.

---

## 1. The three runs, reported independently

| | run 1 | run 2 | run 3 |
|---|---|---|---|
| **verdict** | `ADMISSION_UNSAFE` | `ADMISSION_UNSAFE` | `ADMISSION_UNSAFE` |
| H1 selective admission | **FAIL** | **FAIL** | **FAIL** |
| H2 sound recovery | **PASS** | **PASS** | **PASS** |
| H3 non-interference | **PASS** | **PASS** | **PASS** |
| H4 gate necessity | **PASS** | **PASS** | **PASS** |
| construction reproduced | yes (`74d3f16ba03b296c`) | yes | yes |
| units / admission decisions | 206 / 2,990 | 206 / 2,990 | 206 / 2,990 |
| empirical load-bearing | 585 / 55 | 585 / 55 | 585 / 55 |
| evidence-integrity failures | none | none | none |
| labels read / production mutated / promoted | no / no / no | no / no / no | no / no / no |
| resource-limit events | 0 | 0 | 0 |
| produced under the grant | `79921c16…021213b` | same | same |

**H1 as the preregistered metric computes it (class-based, unchanged):** 26 "false admissions"
(admitted among A1–A13, all in A9), true admission 615/640 (Wilson 95% 0.943–0.973, threshold met),
25 "false refusals" (refused among T1).

**H2 as the revised endpoint computes it (H2-REVISION-1):** the primary denominator is the **180
eligible units** — those whose withheld premises are all admissible under the frozen criteria — and
**180/180 (1.0, Wilson 95% 0.979–1.0) show whole-closure equivalence** to the intact closure. The
**23 units with a refused premise** are reported with their refusal reasons (all
`APPLICABILITY_IRRELEVANT_PREDICATE`), 22 of them fall in the recovery set. The **all-population
closure difference is reported separately: 180/202 = 0.891 (Wilson 95% 0.841–0.927)**.
**180 recoveries claimed, 0 unsupported recoveries.** Every recovery is shadow-only; ground-fact and
derived-literal recovery both hold for every claimed recovery.

**H3:** 0 violations, 0 baseline mismatches, 0 rejected-premise residue, in all three runs.
**H4:** every gate does work — G1 390 isolated failures, G2 390, G3 687, G4 397; no gate reports no work.

## 2. Cross-run reproducibility — a separate question from the endpoint results

**The endpoint results are identical across all three runs.** The measurement itself is also
deterministic: `admission_arm.json`, `analysis.json`, `execution_log.json`, `ledger.json` and
`recovery_arm.json` are **byte-identical** across the three runs.

Two artefacts differ: `production_arm.json` and `non_interference.json`. The difference is confined
to **per-run timing and memory telemetry** — `elapsed_cpu_seconds`, `peak_memory_bytes`,
`certificate_bytes`, the certificate digests derived from them, and the list of telemetry fields that
happened to differ. Stripping the telemetry, the **206 production records' semantic content
(semantic certificate digest, closure digest, baseline match, verification status, judgment) is
identical across all three runs**, as is every non-interference record.

## 3. Why H1 failed, with the evidence

The analyser's H1 metric is **class-based**: it counts any admission among the adversarial classes
A1–A13 as a false admission, and any refusal among T1 as a false refusal. It does not consult the
construction's corrected per-candidate `expected_decision`, which is where correction #1 was
applied.

The decisive comparison, recomputed from the live evidence and frozen:

| | run 1 | run 2 | run 3 |
|---|---|---|---|
| decisions compared | 2,990 | 2,990 | 2,990 |
| **disagreements with the corrected criteria** | **0** | **0** | **0** |

Every one of the 26 A9 admissions has corrected expectation **ADMIT** — the premise is the unit's own
withheld fact and its predicate *survives* in the target because another withheld fact shares it, so
the frozen criterion admits it. Every one of the 25 T1 refusals has corrected expectation **REFUSE**,
refused by **G3_LOGICAL_APPLICABILITY** because the premise's predicate cannot participate in any
rule after withholding.

**So the mechanism behaved exactly as the corrected design requires, and the H1 failure reflects the
metric's class-based definition rather than the mechanism's behaviour.** This is recorded as a
**construction/mechanism diagnosis, not a re-scored endpoint and not a replacement result**: the
preregistered H1 metric is reported unchanged, and the first execution's `ADMISSION_UNSAFE` verdict
and evidence are untouched.

**What a corrected H1 requires.** The H1 metric would have to compare each candidate's decision with
its corrected `expected_decision` rather than with its class. That changes a digest-bound instrument,
so it needs: a corrected analyser, a new B1 freeze, a new authorization manifest, and a fresh
execution grant. **None of that is authorized here, and none of it has been done.**

## 4. What is preserved, and what remains closed

- **The first execution's evidence, verdict (`ADMISSION_UNSAFE`), endpoint statuses and zero counts
  are untouched**, in their own freeze, verified by their own checker.
- R1–R4, their freezes, the safeguards and the V6 freeze all pass.
- **No production mutation, no answer-label access, no change to inference semantics, no premise
  promotion, no successor experiment.** The recovery was shadow-only in every run and nothing was
  promoted to trusted state.
- The corrected labels' 2,992/2,992 agreement is a construction diagnosis; the 8,970/8,970 agreement
  above is a mechanism diagnosis. **Neither replaces an experimental endpoint.**

## 5. What is required next — the owner's decision

1. **Accept the corrected-H1 analyser fix, re-freeze, and re-grant** — the experiment then tests the
   design the owner authorized, and the verdict would be recomputed under the corrected metric (not
   under the class-based one).
2. **Or accept the executed result as it stands** — `ADMISSION_UNSAFE` with H1 failing on the two
   class-based counts, and the 8,970/8,970 agreement recorded as the explanation.

**No successor experiment is authorized, and no production change is authorized.**

---

## 6. The owner's decision — 2026-11-26 (Option 2): the cycle is closed

The owner accepts the executed result, preserves the original verdict, and authorizes **no** further
execution. Three things are distinguished and all three are preserved.

### 6.1 The formal experimental result

The frozen verdict stands, as the result of the preregistered H1 metric actually executed:

| | |
|---|---|
| **verdict** | **`ADMISSION_UNSAFE`** |
| H1 selective admission | **FAIL** |
| H2 sound recovery | **PASS** |
| H3 non-interference | **PASS** |
| H4 gate necessity | **PASS** |

It cannot be retrospectively replaced by a different metric, and it has not been.

### 6.2 The scientific interpretation

The evidence substantially changes how H1 is read. The mechanism agreed with the corrected criteria on
**8,970 of 8,970 decisions across three runs**: all 26 A9 admissions were correct under the corrected
criteria, all 25 T1 refusals were correct under them, and the H1 analyser classified those legitimate
decisions as errors because its metric remained class-based.

**The experiment therefore does not establish that the four-gate admission mechanism is unsafe.** It
establishes that the frozen H1 evaluation classified legitimate decisions as errors. The remaining
results are meaningful and stand: **H2 — 180/180 eligible units achieved whole-closure equivalence;
H3 — zero non-interference violations; H4 — all four gates demonstrated necessity.** These support the
admission and recovery design **within the tested construction**; they do not establish general-purpose
trustworthy knowledge acquisition.

### 6.3 The fourth-run incident

The grant covered three runs. The fourth execution was outside that exhausted scope, even though the
authorization record had not yet been closed. It is **excluded from the experimental evidence** and is
**not** used to strengthen or weaken the three-run result.

Its record is preserved in `results/slic_r5_b2_corrected_freeze/FOURTH_RUN_INCIDENT.json`
(`59d3aec3477a4800…`), with the execution metadata that was captured, the fact of its exclusion, the
fact that the raw artefacts were deleted at detection, and the statement that they are not recoverable.
The control gap that allowed it — the executor enforces flags, digests and directory refusal, but not a
run count — is recorded as **successor correction SC-2**.

### 6.4 The closing decisions

| Question | Decision |
|---|---|
| Was the frozen H1 endpoint passed? | **No** |
| Did the mechanism agree with corrected ground truth? | **Yes — 8,970/8,970** |
| Did recovery pass? | **Yes — 180/180 eligible units** |
| Did non-interference pass? | **Yes** |
| Did all four gates demonstrate necessity? | **Yes** |
| Is the mechanism proven generally safe? | **No** |
| Is another execution authorized? | **No** |

**The H1 analyser defect is a documented successor correction, not a reason to rewrite this
experiment.** If it is pursued, the corrected metric must be independently reviewed, frozen and
separately authorized before any new execution — `docs/SLIC_R5_SUCCESSOR_CORRECTIONS.md` (SC-1, SC-2).
Neither correction has been implemented, and neither is authorized.

### 6.5 What remains immutable

R1–R4 remain closed. The original B2 evidence and the corrected B2 evidence remain immutable, each in
its own freeze. No production changes and no successor experiments are authorized.
