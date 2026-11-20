# ICA-G2/G3 Remediation Report — F-1, F-2, F-3, RL-3

**Branch:** `feature/ica-g2-g3-remediation` (base `f0193a8` = `feature/ica-g2-g3-protocol`)
**Commits:** `c2890d9` (F-1, F-2, F-3, RL-3) · `63c16b7` (n_spikes defect fix)
**Scope:** implementation and technical validation only. **No experiment was run, no experimental seed was accessed or allocated, no experimental artefact was written, no freeze/preregistration/authorization record was created, Icarus `main` was not changed, no Hybrid integration, closed V5.1 evidence untouched.**

> **The instrument is validated; the scientific question is not.** The real-API validation replays the previously demonstrated ICA-M1-1 conditions with that run's already-used seeds. It establishes that the harness interacts faithfully with the real Icarus API under those conditions. It does **not** establish acquisition generalization across the candidate population — that remains the purpose of G2 and is unmeasured.

---

## 1. Resolutions of the four authorized items

### F-1 — leg-2 matrix direction corrected, P-1…P-4 recomputed ✅

**Root cause (two errors).** `route_structure()` read `matrix.indptr[mn9_i]` — MN9_L's **outgoing** edges — instead of the **incoming** weight column `W[:, MN9_L]`. It also read leg-2 over *all* incoming neurons to MN9_L instead of scoping to the cue's own leg-1 targets.

**Fix.** `scripts/ica_g3_predictor.py::route_structure` now takes the leg-2 column via `matrix.tocsc()[:, mn9_i]` and scopes `strong = {t: leg2[t] for t in leg1_targets if leg2.get(t,0) >= STRONG_LEG2}` — exactly `phase2_pool_prefilter.py`'s `group_routes`.

**Verified against the incumbent Phase 2 screen on the same frozen snapshot** (`connectivity_matrix_signed.npz`, run-007) — the review's open question ("do not assume G3 agrees with Phase 2") is now answered with a computed YES for all five candidates:

| Candidate | Phase 2 `max_leg2` | G3 P-1 | Phase 2 `n_strong` | G3 P-3 | Phase 2 `coinc_on_max` | G3 P-2 | Agree |
|---|---:|---:|---:|---:|---:|---:|:---:|
| L_A / GNG521 | 96 | **96** | 1 | **1** | 3.0 | **3.0** | YES |
| L_B / GNG491 | 0 | **0** | 0 | **0** | 0.0 | **0.0** | YES |
| L_C / GNG557 single | 92 | **92** | 1 | **1** | 3.0 | **3.0** | YES |
| L_C / GNG557 group | 92 | **92** | 1 | **1** | 30.0 | **30.0** | YES |
| L_D / GNG610 | 0 | **0** | 0 | **0** | 0.0 | **0.0** | YES |

### F-2 — association identity extraction corrected ✅

**Root cause.** The harness read `final.get("association_id")`, but `fly/api.py::present_cue()` returns `associations` as a **list** and has no `association_id` key — so the value silently became `""`.

**Fix.** `scripts/ica_g2_adapter.py::probe_cue_against()` maps the real list **strictly**: non-empty required, and if an expected id is supplied it must be contained. A missing/empty/mismatched list raises `AssociationIdentityError` — it never defaults. **Validated against the real API:** returns `assoc_43313db60de5` (the acquired id); a bogus expected id raises; an unacquired cue raises.

### F-3 — real Icarus adapter implemented ✅

**`scripts/ica_g2_adapter.py`** drives the actual `fly/api.py`. All five mappings, no stand-ins, no fallbacks:

| # | Requirement | Implementation |
|---|---|---|
| 1 | weight-matrix hashing | `fly.training.weight_matrix_hash(sub.matrix)`; `create()` refuses a substrate whose pristine hash ≠ `384406e9278ae0c0` |
| 2 | real cue presentation & retrieval | `sub.present_cue(...)` via the observation-capturing wrapper |
| 3 | co-sugar via second input port | `sub.step(InputEvent(...))` with `StimulusPort("drive", …, slot=2)` — `present_cue` is cue-only |
| 4 | footprint census, Phase-2-consistent | matrix diff vs pristine; cross-checked against `acquire()`'s own sha/edge-count (raises on mismatch) |
| 5 | association-list mapping | strict list→id mapping, raises on mismatch (F-2) |

An **AST scan** of the adapter's identifiers asserts no `_fake`/`fallback`/`stub`/`mock`/`dummy` — enforced by test.

### RL-3 — P-6 implemented via CSC transpose ✅ (not withdrawn)

`in_degree` is now the CSC column non-zero count, verified against a manual `Wcsc.indptr` computation. Values: L_A 82, L_B **101**, L_C single 8, L_C group 19, L_D 30.

### Additional defect found and fixed during remediation (self-caught)

`n_spikes` is one of the six `SUBSTRATE_MARKERS` the stand-in detector inspects, but `present_cue()` discards the `Observation` it creates, and the harness read `p.get("n_spikes", 0)` — **silently writing zeros**, exactly the fixed-value signature a stand-in produces. Fixed in `63c16b7`: the adapter now **observes** the real `Observation` `present_cue()` produces (wrapping `sub.step` for the call duration, restored in `finally`, asserting exactly one observation), and the harness reads `p["n_spikes"]` so a missing key raises. Real values: 10,682–11,325 across probes — varying, not fixed.

---

## 2. Corrected predictor calculations

Computed on the frozen snapshot (run-007), incoming-direction leg-2, leg-1-scoped:

| Candidate | P-1 leg2 | P-2 coinc | P-3 strong | P-4 surplus | P-6 in_deg | P-7 bodies | P-8 divers |
|---|---:|---:|---:|---:|---:|---:|---:|
| L_A / GNG521 | 96.0 | 3.0 | 1 | −8.00 | 82 | 2 | 24 |
| L_B / GNG491 | 0.0 | 0.0 | 0 | 0.00 | **101** | 1 | 47 |
| L_C / GNG557 single | 92.0 | 3.0 | 1 | −8.00 | 8 | 1 | 9 |
| L_C / GNG557 group | 92.0 | 30.0 | 1 | 19.00 | 19 | 2 | 20 |
| L_D / GNG610 | 0.0 | 0.0 | 0 | 0.00 | 30 | 1 | 60 |

**Reading against the measured outcomes:** L_B **acquired** despite leg-2 = 0 and with the **highest** in_degree (101); L_C **failed** despite leg-2 = 92. This confirms the owner's pre-registered expectation (see `SIR_G2_G3_PRE_EXECUTION_EXPECTATION_REGISTER.md`): correctly calculated leg-2 is **not** currently expected to be a reliable learnability predictor. **No predictor, threshold, candidate set or decision criterion was weakened or replaced.** `NOT-PREDICTIVE (BOUNDED)` remains a legitimate outcome.

---

## 3. Real-API adapter mappings and validation evidence

Technical validation only — it replays the **already-run** ICA-M1-1 Phase C sequence using that run's own already-used seeds; it allocates no new seed space and writes no experimental artefact.

| Check | Result |
|---|---|
| Substrate identity (API 1.1.0, schema 1, pristine hash `384406e9278ae0c0`, run-007) | OK |
| `acquire()` association id / n_edges / footprint sha | reproduces `assoc_43313db60de5` / 25 / `43313db60de5…f2589` |
| Cue-alone readout | **84.0 Hz** (recorded 84.0) |
| F-2 mapping returns acquired id; bogus id raises; unacquired cue raises | OK / raises / raises |
| Wrong-cue control (L_B) | **0.0 Hz**, not retrieved (recorded 0.0) |
| Co-sugar via port 2 | 86.0 Hz, within the frozen band |
| Footprint census vs `acquire()` contract | agrees (sha + edge count) |
| Retention across 5 blanks | hash unchanged, still retrieved |
| No-learning control | **0.0 Hz**, matrix left pristine (uses `acquire_no_learning`; the API's disarmed-acquire guard is respected, not bypassed) |
| **Full harness cell vs real adapter** | **all six evidence items present, `validate_rep` → NONE**, exit 0 |

---

## 4. Test results

- **G2/G3 protocol suite: 86 passed** (77 original + 9 remediation, incl. F-1 direction, F-1 leg-1 scoping, RL-3 in-degree vs manual CSC, F-2 list mapping, F-3 five mappings + AST no-stand-in scan, n_spikes never defaulted).
- **Full repository suite: 292 passed, 1 warning, exit 0** (run on the committed tree after all remediation commits).

---

## 5. Specification-to-implementation traceability

| Frozen spec element | Location in code | Status |
|---|---|---|
| `RETRIEVAL_HZ = 41.5` (fly/api.py:42) | `ica_g2_g3_spec.py:32` | unchanged |
| 8 mandatory cells | `MANDATORY_CELLS` | unchanged |
| 6 evidence items | `EVIDENCE_ITEMS`; `evidence_record()`; `validate_rep()` | enforced; real-substrate record passes all six |
| 6 substrate markers (stand-in detection) | `SUBSTRATE_MARKERS`; `check_fixed_value_stand_in` | n_spikes now real (defect fixed) |
| 5 controls | `CONTROL_NAMES`; harness `controls` block | all emitted against real API |
| P-1…P-10, P-9 expected-fail control | `PREDICTORS`, `EXPECTED_FAIL_CONTROL`, `candidate_values` | definitions unchanged; P-6 now computed |
| V1…V5 criteria, thresholds (3-of-4, 2/2, margin 0.25) | `G3_CRITERIA`, `V1_MIN_CORRECT`, `VAL_MIN_*`, `V5_EXCLUSION_MARGIN` | unchanged |
| 5 G3 verdict classes, Amendment A1 ordering | `VERDICT_CLASSES`, `evaluate_g3` | ordering note preserved; all classes reachable |
| Fail-closed ordering | `validate_rep` / `InvalidEvidence` | unchanged |

---

## 6. Changed files, branch, commits

Branch `feature/ica-g2-g3-remediation`; base `f0193a87d227ef3d9174d6006319d5b59141b8f5`; `main` untouched at `135a8d661acc59f6f2f487e1827c493d36dd18b1`; working tree clean.

| File | sha256 |
|---|---|
| `scripts/ica_g2_adapter.py` (new) | `12e0894971f62d378a720f1b8d38140f666569994dc47df6d47e52fb3e96c3b6` |
| `scripts/ica_g2_harness.py` | `ecbac4a1582f5e89a4b93a5e66ccbf244c54272dc13d3cd6fc5ecf34985cd125` |
| `scripts/ica_g3_predictor.py` | `ca12abcc026000514bc0a6c1ad7995a0b6d6530c44de93822c15fee73913fab7` |
| `tests/test_ica_g2_g3_protocol.py` | `4d4e0f85dd748d405d6074fe132e5a26ff2f5c00af553cb20e6c8eb581306180` |

(Unchanged: `scripts/ica_g2_g3_spec.py` `856f1d18…`, `scripts/ica_g2_g3_analysis.py` `4c69367b…`)

Commits: `c2890d9e19abb73849aa710510f4deea38039d37`, `63c16b7686c8ba8164ae4ad3015559c097922b43`.

---

## 7. Protected repositories and historical evidence — verified intact

- **fly-cognition `main`** at `135a8d6` — the remediation branch diverges from `f0193a8`, not from `main`; `main` not moved.
- **Icarus `fly/`** — no file under `fly/` changed by any remediation commit (`git diff` touches only `scripts/` and `tests/`).
- **Closed V5.1/V5/V4 evidence** — all 8 hashes in `results/m1_stage3_v51/_pre_execution_hashes.json` re-verified byte-identical (FROZEN_PROTOCOL_MANIFEST, preregistration, seed_manifest, gates, validation_report, V5/V4 execution logs). **ALL OK.**
- **SIR program** — only added untracked docs (`SIR_G2_G3_PRE_EXECUTION_EXPECTATION_REGISTER.md`, this report); the pre-existing `src/m1` modifications predate this remediation and were not touched.
- **ALS** — not a git repo at its path; not touched by any action in this remediation.

---

## 8. Remaining limitations and execution blockers

1. **No experiment has been run.** The harness is validated against the real API but has never executed the G2 matrix; experimental execution and seed allocation remain unauthorized and require a separate decision.
2. **Leg-2 (and in-degree) are measured as not separating the existing outcomes** — consistent with the recorded expectation; G3's verdict is likely `NOT-PREDICTIVE (BOUNDED)`. That is a reportable result, not a defect.
3. **The structural screen excludes the cue that acquired (L_B, leg2=0) and admits the cue that failed (L_C, leg2=92)** — so the screen must never be used to select the G2 acquisition matrix; the matrix is the eight preregistered cells. Recorded in the expectation register.
4. **P-9 (engagement) expected to fail** and is retained as the designated control.
5. **DEV/VAL split and seed allocation are not yet defined** — required before any G3 run.
6. The adapter's observation capture relies on `present_cue()` calling `step()` exactly once; the capture asserts this and raises if the API contract changes.

**Stopping here, as instructed.** Experimental execution requires a separate decision.
