# ICA-G2/G3 — Experimental Package Specification (DEV/VAL Split and Seed Manifest)

**Status:** **PACKAGE PREPARED — NOT FROZEN, NOT PREREGISTERED, NOT AUTHORIZED, NOT EXECUTED.**
No experiment has been run. No experimental seed has been executed or consumed. No freeze manifest exists. No authorization record exists.

**Date:** 2026-11-16
**Decision origin:** owner's instruction, 2026-11-16 — *"the next authorized task should be preparation of the G2/G3 experimental package only. No execution, no seed consumption, no freeze and no authorization until their respective decisions."*

**Branch:** `feature/ica-g2-g3-remediation` · **Package commit:** `38c930cfc9f6d55e276eb77b965bfe5feaab4c06`
**Generated artefacts (git-tracked, byte-identical on regeneration):**
- `fly-cognition/results/ica_g2_g3/G2_G3_SPLIT.json`
- `fly-cognition/results/ica_g2_g3/G2_G3_SEED_MANIFEST.json`
- generator: `fly-cognition/scripts/ica_g2_g3_package.py`

---

## 1. What this package is, and what it is not

It is the **design** of the G2/G3 experiment: which candidates are in DEV, which are in VAL, how the predictor is developed on DEV and evaluated on VAL, and which seeds go to which slot.

It is **not** evidence. Nothing here has been run. The seed manifest allocates seed *slots*; it does not execute a seed. The split is a partition of candidate populations; it does not acquire anything.

---

## 2. The DEV/VAL split

### 2.1 DEV — unchanged

**The four cues whose acquisition outcomes are already measured and already inspected.** Their outcomes are known to the protocol author, which is exactly why DEV can only *screen* candidates and *fit* thresholds, never validate.

| Cue | Group | Bodies | Measured outcome (already inspected) |
|---|---|---|---|
| L_A | GNG521 | 15957, 16327 | **ACQUIRED** — 84.0 Hz |
| L_B | GNG491 | 14094 | **ACQUIRED** — 72/77, 72/67 Hz |
| L_C | GNG557 | 12595 | **NOT-ACQUIRED** — 8/9 Hz |
| L_D | GNG610 | 128102 | **NOT-ACQUIRED** — 33/22, 14/25 Hz |

**Unchanged from the approved specifications.** The owner required the existing candidate definitions, acquisition criteria, predictor thresholds and statistical rules to be preserved, and they are.

### 2.2 VAL — held out entirely

**Eligibility rules, applied in this order and recorded in the split JSON:**

| Rule | Definition | Result |
|---|---|---|
| **E1** population | cholinergic, non-sensory/motor type-groups in the frozen snapshot; degree bands 5 ≤ in ≤ 400, 5 ≤ out ≤ 200 | **789** groups |
| **E2** phase-2 raw screen | `max_leg2 ≥ 20` (the frozen `STRONG` cut) | **111** groups |
| **E3** never previously measured | no measurement artefact under `results/` names the type | −13 → 98 |
| **E4** never previously acquired | `GNG521, GNG557, GNG611, GNG622, PRW043, GNG491, GNG610` excluded outright | — |

**E3 — the 13 excluded because they were previously measured:** `ANXXX255, ANXXX462a, BM_Taste, GNG029, GNG108, GNG197, GNG224, GNG318, GNG380, GNG518, GNG521, GNG557, TPMN2`.

> **Why this rule is not cosmetic.** A VAL cue that has already been probed carries an inherited measurement. If one of those cues is then run, a reader cannot tell a fresh result from a remembered one, and a "held-out" claim becomes false in the only sense that matters. The exclusion list is published in the split JSON with the artefact that flagged each type.
>
> **Structural artefacts do not count as measurements.** `pool_prefilter.json`, `survivor_geometry.json`, `reachability_census.json` and `expressibility_audit.json` are weight scans — they read the frozen matrix, they do not drive the substrate. A type named only in those remains eligible.

**The full eligible list is frozen, not a subset.** Which cues are actually *acquired* is decided by the frozen cell list, not by this document. Freezing the whole screened-and-eligible pool keeps the screen's selectivity a **measured quantity** for V5 — if a subset were frozen here, the exclusion rate would be unrecoverable and V5 uncomputable.

### 2.3 The expected-class split is computed, not chosen

The G3 specification requires the validation set to contain cues in both outcome classes, and requires "expected failure" to be determined "from the DEV pattern plus structural screening only … on cues never acquired."

**Computing which predictors can even be fitted on DEV** (using the production `threshold_from_dev`, not a re-implementation):

| Candidate | Separates on DEV? | Why |
|---|---|---|
| **P-1** `leg2_max` | **NO** | max not-acquired 92 ≥ min acquired 0 |
| **P-2** `coincident_leg1` | **NO** | max not-acquired 3 ≥ min acquired 0 |
| **P-3** `strong_leg2_target_count` | **NO** | max not-acquired 1 ≥ min acquired 0 |
| **P-4** `leg1_surplus` | **NO** | max not-acquired 0 ≥ min acquired −8 |
| **P-5** `out_degree` | **NO** | max not-acquired 60 ≥ min acquired 30 |
| **P-6** `in_degree` | **YES** | acquired {82, 101}, failed {8, 30} → threshold **56**, higher-is-acquirable |
| **P-7** `body_count` | **NO** | max not-acquired 1 ≥ min acquired 1 |
| **P-8** `target_diversity` | **NO** | max not-acquired 60 ≥ min acquired 24 |

**Exactly one candidate predictor separates the DEV classes: P-6 (`in_degree`), at threshold 56.** Every other candidate overlaps and therefore **cannot be fitted at all** — `threshold_from_dev` raises `ScopeError`. They are not "weak predictors"; they have no transferable threshold.

> **This is the owner's recorded expectation, borne out by computation.** The corrected leg-2 measure does not separate the outcomes and is not even fittable on DEV. P-1 and P-2 both have the acquired cue L_B at the bottom of their range and the failed cue L_C at the top. **The structural screen, applied to the measured values, would exclude the cue that acquired (L_B, leg-2 = 0) and admit the cue that failed (L_C, leg-2 = 92).**

**Consequence for the expected-class split:** because P-6 is the only predictor with a transferable threshold, the expected-class partition is P-6-based:

| Class | Rule (DEV-fitted, transferred unchanged) | Count |
|---|---|---|
| expected-**FAIL** | `P-6 < 56` | **32** |
| expected-**SUCCEED** | `P-6 ≥ 56` | **66** |

Both satisfy the frozen `VAL_MIN_EXPECTED_FAIL = 2` / `VAL_MIN_EXPECTED_SUCCEED = 2` with margin.

**Representative boundary cases** (the full list is in the split JSON):

| expected-FAIL (lowest P-6) | | expected-SUCCEED (nearest the threshold) | |
|---|---:|---|---:|
| `ANXXX072` n=1 | P-6 = 5 | `GNG046` n=2 | P-6 = 56 |
| `GNG450` n=1 | P-6 = 5 | `GNG472` n=2 | P-6 = 56 |
| `AN08B005` n=1 | P-6 = 7 | `CB2551b` n=4 | P-6 = 57 |
| `AN27X011` n=1 | P-6 = 7 | `ENS1` n=6 | P-6 = 58 |
| `ANXXX037` n=1 | P-6 = 7 | `SMP603` n=2 | P-6 = 58 |

---

## 3. How the predictor is developed on DEV and evaluated on VAL

### 3.1 Development (DEV only)

1. Run the G2 protocol on the four DEV cues under the eight frozen mandatory cells, 4 reps per cell. **The DEV replay must reproduce** — L_A and L_B acquire, L_C and L_D fail at dose 20. If it does not, **stop and report non-reproduction**; do not fit thresholds on unreproduced data.
2. Compute each candidate's structural values from the frozen snapshot alone (no simulation, no probe of the cue).
3. For each candidate, attempt `threshold_from_dev`. **Only candidates that separate may carry a threshold.** On the current DEV data that is **P-6 alone**, at 56.
4. Record the DEV confusion matrix and the fitted threshold. **This is the only quantity transferred to VAL.**

### 3.2 Evaluation (VAL only)

1. **Before any VAL acquisition**, compute P-1…P-8 for all 98 eligible VAL candidates from the frozen snapshot. P-9 and P-10 are measured on a pristine, plasticity-disarmed probe and are likewise computed pre-acquisition.
2. Apply the **DEV-fitted P-6 threshold of 56, unchanged**, to each VAL candidate → a predicted class.
3. Then run the G2 acquisition protocol on the VAL candidates (dose 20, incumbent drive, 4 reps each) to obtain the observed classes.
4. Apply the frozen criteria V1–V5, in the frozen fail-closed order (V1–V2 → null-predictor check → V5 → no-candidate → PREDICTIVE).

### 3.3 The criteria are unchanged

V1 (≥ 3 of 4 with both classes present), V2 (no false positives), V3 (threshold transferred, not refitted), V4 (computable pre-acquisition), V5 (screen exclusion rate bounded by DEV + 0.25), the five verdict classes, and the Amendment A1 branch ordering are all as approved. **No threshold was moved, no criterion was relaxed, no candidate set was shrunk.**

### 3.4 What the controls do

- **Null predictor** (always "acquires") and **anti-predictor** (always "does not acquire") run on the same VAL data. If the null predictor satisfies V1, the verdict is `CRITERION-TOO-WEAK` — this is what stops V1 from being satisfied by a trivial rule.
- **V2 is the owner's constraint as a mechanism.** It forbids a predictor from waving through a cue that then fails, so a predictor can never be used as an exclusion device. It is deliberately asymmetric, and the asymmetry was preregistered, not chosen after seeing results.
- **The exclusion rate is reported on DEV as well as VAL**, so the screen's selectivity is a measured quantity rather than an invisible filter.

---

## 4. The seed manifest

### 4.1 Allocation

Each **slot** gets its own stride-wide block:

| Partition | Slots | Rule |
|---|---|---|
| DEV | 32 (8 frozen mandatory cells × 4 reps) | `seed_base = 5,000,000 + i × 1000` |
| VAL | 392 (98 eligible candidates × 4 reps) | `seed_base = 5,100,000 + i × 1000` |

Each slot's **expanded space** is `[seed_base, seed_base+999]` — the harness's own offsets (`+1, +2, +3, +4, +100+i, +997, +998, +999`, plus `acquire()`'s `+t`). The stride of 1000 makes every expanded space disjoint, **including between the four reps of one candidate**.

### 4.2 Whole-space collision check

Every seed in every expanded space was claimed in one registry against every prior seed space:

| Prior space | Range |
|---|---|
| dev/confirm/P6/P7 | 3,000,000 – 3,220,000 |
| P7B screen | 2,200,000 – 2,299,999 |
| P7B acq/l6b/l4b | 2,400,000 – 2,699,999 |
| ICA-M1-1 Phase B (launch manifest, expanded) | 3,400,000 – 3,420,000 |
| wp4 internal | 31,500 – 38,199 |
| `fly.acquire` default | 3,300,000 – 3,300,099 |

**Result: 1,070,802 seeds claimed, 0 collisions, 0 historical overlaps.** The new DEV and VAL spaces are disjoint from every prior space.

### 4.3 The allocation cannot be outcome-dependent

The rule is a pure function of the **slot index**. It reads no outcome, no measurement and no result. It is therefore impossible for seed selection or reassignment to be influenced by observed outcomes — not by rule, but by construction. A regression test asserts the seed base of every slot equals its index-derived formula.

### 4.4 Seeds are verified from artefacts, never from configuration

At execution time the seeds actually used must be read from the per-trial history, not from the launcher configuration. This is a standing rule from the G2/G3 specifications and is carried forward unchanged.

---

## 5. Defects found and fixed during package preparation

**Both were caught by the package's own guards, not by inspection.**

### 5.1 The generator read back its own output

The first run wrote the split file. The second run read that file as a "measurement artefact" — and every candidate it named became ineligible. **The eligible set collapsed from 98 to 1.** The generator was poisoning its own input.

**Fix:** the eligibility decision is now a pure function of the frozen snapshot and the historical record; `results/ica_g2_g3/` is excluded from the measurement scan. A regression test pins it (`test_package_generator_does_not_read_its_own_output`).

### 5.2 The collision check reported 20,001 collisions — all prior-vs-prior

Every one was a duplicated ICA-M1-1 entry in the registry. **An overlap between two historical spaces is a fact about the past, not a defect in this package**; only a collision involving a new DEV or VAL space is fatal. The two categories are now reported separately, and the new spaces have zero collisions.

### 5.3 The class-balance guard fired correctly

The balance check (`≥ 2` / `≥ 2`) is what surfaced defect 5.1 — the generator aborted with `VAL class balance insufficient` rather than silently emitting a degenerate package. **The guard did its job.**

---

## 6. Verification

| Check | Result |
|---|---|
| G2/G3 test suite | **94 passed** (8 new package tests) |
| Split regeneration | **byte-identical** (sha256 `866a5198…`) |
| Seed manifest regeneration | **byte-identical** (sha256 `6d2ed061…`) |
| Whole-space seed collisions | **0** |
| Historical seed-space overlaps | **0** |
| VAL class balance | 32 expected-FAIL / 66 expected-SUCCEED (need 2/2) |
| DEV membership | exactly `GNG491, GNG521, GNG557, GNG610` |
| Previously-measured/acquired groups in VAL | **none** |
| Package artefacts tracked in git | yes (`.gitignore` updated) |
| Working tree | clean |

---

## 7. Boundaries observed

| Not done | |
|---|---|
| Experimental execution | **none** — no substrate was driven for any VAL or DEV cue |
| Experimental seed consumption | **none** — seeds are allocated as slots, never executed |
| Freeze / preregistration | **none** — the package is generated, not frozen |
| Authorization record | **none** |
| Changes to Icarus `main` | **none** — `main` remains at `135a8d6` |
| Hybrid integration | **none** |
| Modification of closed V5.1 evidence | **none** — all 8 recorded hashes re-verified byte-identical |
| Predictor / threshold / criterion changes | **none** — all frozen as approved |

---

## 8. Remaining limitations

1. **The package is not frozen.** It is a generated document awaiting the independent package review and the freeze decision, which are separate gates.
2. **Only P-6 can be tested.** The other seven structural candidates have no DEV-fittable threshold, so G3's held-out evaluation will report them as unfittable rather than as failed. That is a true result about the DEV data, not a defect — but it means **the held-out test has one predictor, not eight.**
3. **P-6's threshold is fitted on two acquired and two failed cues.** A threshold fitted on 2-vs-2 is fragile by construction; the held-out result is genuinely uncertain, and the CIs must be quoted.
4. **n = 98 VAL candidates × 4 reps = 392 acquisition cells**, plus 32 DEV cells. This is a large matrix against a per-cell runtime of minutes — the execution window is substantial and must be planned before authorization.
5. **The expected-class split is P-6-based, so P-6 is the only candidate with a non-degenerate expected-class partition.** Its held-out performance is therefore the only one where V2's expected-fail class has a meaning. The other candidates are reported, but their V2 behaviour on a P-6-derived expected-fail class is not informative about them.
6. **The population is the screened population.** Generalisation beyond the phase-2 screened population is not tested, and L2 of the G3 specification continues to bound the claim's scope.

---

## 9. The next gates

| Gate | Status |
|---|---|
| 1. Package preparation | **DONE — this document** |
| 2. Independent package review | not started |
| 3. Freeze (hash-bind the exact package) | not started — requires gate 2 |
| 4. Execution authorization | not started — requires gate 3 |

**A frozen package does not authorize execution.** Each gate is separate and requires its own decision.
