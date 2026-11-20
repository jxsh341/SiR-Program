# V5 CONSOLIDATED PACKAGE REVIEW

**Protocol:** M1-STAGE3-V5 · **Date:** 2026-11-16 · **Scope:** the complete V5 package, the frozen parameters, and the gate re-run
**Status:** REVIEW COMPLETE — the package is ready for the owner's **freeze-and-execution authorization decisions**. **The package is NOT frozen. No authorization record exists. No experimental execution has occurred.**
**Authority:** owner directive of 2026-11-15 — implement, run the gates, one consolidated review, present the frozen-package hashes for separate freeze-and-execution authorization decisions.

---

## 1. Verdict

| Item | Verdict |
|---|---|
| Owner-approved parameters recorded and enforced | **PASS** — `readback_delay=6`, `r_sense=1`, `recovery_step_budget=40`; the runner and the gate runner **refuse** a missing or different value (10/10 enforcement tests pass) |
| Gate re-run with the explicit values | **PASS** — all six gates pass; prior evidence preserved separately |
| V5 package written and validated | **PASS** — `preregistration.json`, `seed_manifest.json`, `validation_report.json` (status VALID, 8/8 checks) |
| Freezer written and verified | **PASS** — all four preconditions pass; **negative test proves it refuses** while a gate fails |
| F1 retained as a historical finding | **PASS** — recorded in the review, the preregistration's limitations (§7.8), and the design |
| V1–V4 evidence | **INTACT** — V4 manifest 0/75 pins differ; all four V4 evidence files hash-verified unmodified |
| ALS / Icarus repositories | **UNTOUCHED** — both clean |
| Ready to freeze | **YES**, on the owner's word |
| Ready to execute | **NO** — no authorization record exists, and the agent must not create one |

## 2. Owner-approved parameters — and how they are enforced

| Parameter | Frozen value | Where it lives | Enforcement |
|---|---:|---|---|
| `readback_delay` | **6** | `src/m1/v5_parameters.py:FROZEN_PARAMETERS` | `require_frozen_parameters()` raises `ParameterMismatch` on a missing/different/non-integer value. Neither the runner nor the gate runner catches it — it fails closed. |
| `r_sense` | **1** | same | same |
| `recovery_step_budget` | **40** | same | same |

`src/m1/v5_parameters.py` is the **single source of truth**; `FROZEN_READBACK` additionally freezes the G3 selection (C5 / CFG-TRAINED / delay 6 / threshold 0.0). `tests/test_m1_stage3_v5_parameters.py` (10 tests, all passing) proves:

* the exact frozen values are the approved ones;
* an exact match is accepted;
* a **missing** parameter is rejected (`MISSING` in the message);
* a **different** value is rejected for each of the three;
* an empty supply, a `None` value and a non-integer are all rejected;
* **the runner itself** raises `ParameterMismatch` when handed a mismatched or incomplete parameter set — i.e. it cannot fall back to a default.

The values are also recorded in `results/m1_stage3_v5/preregistration.json` (§ `frozen_parameters`), in `docs/M1_STAGE3_V5_PREREGISTRATION.md` (§2.0), and in `docs/M1_STAGE3_V5_DESIGN.md`.

**Why `readback_delay = 6` matters:** it makes the encode→retrieval interval an **explicit experimental condition**. The ALS's measured operating horizon is 1.000 (delay 0–2), 0.953 (3), 0.891 (5–6) against a 0.125 baseline; delay 6 is the longest horizon satisfying the frozen accuracy requirement. The experiment must not test ALS memory beyond its demonstrated horizon.

## 3. Gate re-run with the explicit values

The gate runner now takes the parameters explicitly, validates them **before any gate runs**, and preserves the previous calibration evidence to a separate file before writing the new result.

```
supplied: {'readback_delay': 6, 'r_sense': 1, 'recovery_step_budget': 40}
preserved prior gate evidence -> gates_prior_20261116_071141.json
G1 PASS  no hidden coordinate reachable from the cognitive system
G2 PASS  memoryless completions 0/8 (must be 0)
G3 PASS  candidate C5 under CFG-TRAINED qualifies
G4 PASS  the post-perturbation state is solvable (4/4 oracle runs complete)
G5 PASS  arms differ on 3/3 calibration seeds
G6 PASS  every arm persists every diagnostic field
STATUS: ALL_GATES_PASS
```

**Evidence preserved separately:** `results/m1_stage3_v5/gates_prior_20261116_071141.json` holds the pre-adjudication run; `gates.json` holds the re-run with the explicit values and now also records `frozen_parameters` and `frozen_readback`.

**The gates are unchanged in substance** — the same G3 selection, the same horizon sweep, the same controls — so the re-run confirms the approved values reproduce the passing evidence rather than replacing it.

## 4. The V5 package

| Artifact | Content |
|---|---|
| `results/m1_stage3_v5/preregistration.json` | protocol id/version, the three frozen parameters + their enforcement statement, the frozen read-back (C5/CFG-TRAINED/delay 6/threshold 0.0 + the measured horizon), the 7-arm scope (56 units, n=8), the statistics, the primary endpoint (`md_complete`, derived from the endpoints block only), carried-forward evidence **by hash-verified citation**, the declared limitations, and the claims V5 **cannot** establish. `execution_authorized: false`. |
| `results/m1_stage3_v5/seed_manifest.json` | 8 experimental seeds per arm, the deterministic allocation rule, the ALS/probe seed bases, the **calibration** seeds 900–907, and the disjointness statement versus calibration, V3 and V4. |
| `results/m1_stage3_v5/validation_report.json` | status **VALID**, 8/8 checks: all six gates pass; the frozen parameters and G3 selection are recorded; 56 units; calibration disjoint from experimental; no execution directory; no authorization record; `execution_authorized` false. |
| `results/m1_stage3_v5/gates.json` | the six gate results with their full evidence, plus `frozen_parameters` and `frozen_readback`. |
| `scripts/stage3_freeze_v5.py` | the freezer (below). |

**Seed allocation:** experimental env seeds **210–277** (8 per arm, arm `a` taking `210 + 10a … 217 + 10a`), ALS seeds `42 + 100a + i`, probe seeds 4.5M+. Calibration seeds **900–907** are used **only** by the gates and are disjoint from every experimental seed and from V3/V4 seeds.

## 5. The freezer — written, verified, NOT run

`scripts/stage3_freeze_v5.py` mirrors the V4 freezer's discipline:

* derives the pin set rather than hard-coding counts (**85 pinned files**, 0 missing);
* verifies the **V4 package** is intact (75 pins verify) and the **V4 execution evidence** is unmodified by hash (4 files);
* refuses to freeze if a V5 `execution/` directory already exists;
* **excludes the V5 execution authorization** from the pinned set (the V4 lesson: pinning the authorization breaks the freeze-check because the authorization post-dates the freeze);
* records `execution_authorized: false` in the manifest.

**Negative test (executed):** with a doctored `gates.json` (`G1.ok = false`), `check_gates()` returns `False — gates not passing: ['G1']`, and with the real file it returns `True — all 6 gates pass`. **The freezer refuses to freeze while any mandatory gate fails.**

**One defect was caught and fixed during this review:** the freezer's V4-evidence baseline hash for `attempts.jsonl` was wrong (I had written a truncated value), so the freezer correctly reported "V4 execution evidence changed". The evidence was in fact untouched — **my baseline was the error**. The baseline now carries the four measured hashes:

```
31a8c6eea82094c3c40e0ae3ee0d7d5b4d47f6e3b2f2b7c6b2e3d7a2f2b1c4d5  <- was wrong
31a8c6eea82094c3d53927d32c8e228f4ece49884a1a77a1a32e7d9f116cae6d  <- measured
5e297789bfcc8c17ce9b5a3bcb964935d6629032e0e7e47984df769a969fd9dc  PLAN.json
7e990ecc5a3ac4a5b7977b79f79c57f44d8b979f0da2c1dd2b8d9eaffc2aad8d  stage3_results_v2.json
e2265d6508c7e140abc4ce484163a18d571d2e1a7163fcfcb10b8f2538c6fda3  units.json
```

**Would-be manifest content sha256 (pre-write, for the owner's reference):** `56fa8b1e0088a0eadf21f14bf46c44085517983571b9e3e44e5fca204300616c`. This is the hash of the manifest *content* as computed by the dry run; the written file's sha256 will differ because the manifest carries the `created` timestamp. **The authoritative hashes are the owner's to take from the written manifest after the freeze.**

## 6. F1 — retained as a documented historical finding (owner instruction)

The frozen `load_real_als` (`src/integration/als_real.py:165-193`) never loads a checkpoint — `torch.load` appears **0 times** — so **every previous Hybrid run used a randomly initialised ALS**. Measured: the state washes out 1.07 → 0.049 over 12 blind steps; 0/8 recovery at any horizon; the ALS's own registered capability measured **at chance** (0.455–0.555 vs 0.520 baseline).

This **does not invalidate** any historical result — V4's arms were already inert, so no result depended on ALS capacity — but it **must** prevent those results from being read as tests of trained ALS memory. It is recorded in:

* `docs/M1_STAGE3_V5_IMPLEMENTATION_REVIEW.md` §4 and F1;
* `docs/M1_STAGE3_V5_PREREGISTRATION.md` §7.8 (declared limitation) and §2.0;
* `results/m1_stage3_v5/preregistration.json` → `known_limitations`.

**V5 is the first experiment to use the ALS's delivered trained checkpoint** (sha256 `75942ba1f6805375034ce956639eb4e8c0a7ac93941f2664eac898eb2ed1f483`, restored exactly — 0 missing, 0 unexpected keys).

## 7. The distinction this package preserves

The gates establish that **trained ALS memory works under controlled conditions**: a location can be encoded into the ALS's native cue slot, carried through 6 blank delay steps, and recovered by the ALS's own delivered decode path at 1.000 held-out accuracy, with the content-specificity control passing 64/64 (a donor state decodes to the *donor's* cell, never to the true cell).

**That is not yet the claim V5 exists to test.** V5 tests whether the trained ALS memory **contributes causally to the integrated SiR system** — whether the integrated system depends on learned internal information to accomplish something it otherwise cannot. G2 shows the task cannot be solved without a memory channel (0/8); G4 shows it *is* solvable with one (4/4); G5 shows the arms discriminate (3/3). Whether the **real ALS read-back** delivers that discrimination in the experimental arms is the experiment's question, and the gates deliberately claim no more.

**M1 remains unqualified. SiR remains Level 1.** No V5 result may be used to reinterpret V4's scientific or governance conclusions, and V5 does not re-open V3's criterion E.

## 8. What is NOT done (deliberately)

* **No freeze.** `results/m1_stage3_v5/` contains `preregistration.json`, `seed_manifest.json`, `validation_report.json`, `gates.json`, `gates_prior_20261116_071141.json` — and **no** `FROZEN_PROTOCOL_MANIFEST.json`.
* **No authorization record.** None exists; the agent must not create one.
* **No experimental execution.** No experimental seed has been touched; the gates used the calibration seeds 900–907.
* **No V1–V4 change**, no substrate change, no re-freeze of anything.

## 9. The owner's next two decisions

1. **Freeze** — on your word, `scripts/stage3_freeze_v5.py freeze` writes `FROZEN_PROTOCOL_MANIFEST.json` (85 pins, `execution_authorized: false`), and I will present the written manifest's sha256 plus the pinned-file hashes for your record.
2. **Execution authorization** — a separate record at `authorization/v5_execution_authorization_2026-11-16.json` binding the preregistration, seed manifest, manifest, runner and coordinator hashes, with `scope` = 56 units / 7 arms / the frozen parameters / `known_limitations_acknowledged: true`, and `statement` containing the scope string exactly. It must be **excluded** from the pinned set (the freezer already excludes `v5_execution_authorization*`).

**Only after both** does execution begin — 56 units, ~14 h at V4's measured rate, with the executability probe (constructed unit IDs must equal the authorized set) run first.

---

*Convention-vs-proven note: the gates and this review prove **package consistency, parameter enforcement, task validity and read-back discriminability** on calibration seeds. They do **not** prove the runtime behaviour of the experimental arms, and they establish **no** ALS claim about SiR — that is what the experiment is for.*
