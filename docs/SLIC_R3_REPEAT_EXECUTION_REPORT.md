# SLIC-R3 — D24 repeat run (authorized)

**Authorized:** yes — `authorization/slic_r3_reauthorization_2026-11-25.json`, owner grant of
2026-11-25, scope `docs/SLIC_R3_REAUTHORIZATION_REQUEST.md` (D24).

**Verdict: `COMPLETENESS_OBSTACLES_CHARACTERIZED`. All seven preregistered endpoints pass,
established independently on this run's own evidence.**

> **This report is the repeat only.** The original run in `results/slic_r3_run/` is retained
> separately and **byte-identical**, and its authorization status remains **UNRESOLVED** — the
> D24 grant does not ratify the original executor re-bind. Reproducibility against the original
> is reported in **section 6, separately** from endpoint satisfaction, and is never used as a
> substitute for an endpoint.

## 1. Authorization and pre-execution verification

| item | value |
|---|---|
| authorization record | `authorization/slic_r3_reauthorization_2026-11-25.json` |
| decision | D24, owner grant 2026-11-25 |
| executor bound | `4f6e99cb59d0a032…` — **the corrected executor**, unchanged since INC-6 |
| preregistration | `a9e537ec63531364…` (unchanged) |
| unit manifest | `78be0b49a278367f…` (unchanged) |
| population | **71 units** — A_CORE 20, B_CONTRAST 15, C_CONTROL 36 (unchanged) |
| scope / n_units | `slic-r3-polarity-aware-derivation-analysis` / 71 (unchanged) |

**All ten bound digests were verified twice** — once when the authorization record was created
and again immediately before execution — against the live files, the record, and the prepared
template, with every template field byte-identical except the four the owner completes
(`experiment_execution_authorized`, `approver`, `created`, `statement`). The record was accepted
by the live verifier (`R3.verify_r3_authorization`). Nothing differed; nothing was regenerated.

## 2. Endpoints — independent, on this run's own evidence

| id | endpoint | result |
|---|---|---|
| **Q1** | polarity characterisation | **PASS** — 71/71 classified, 0 unclassified, 0 `CHAIN_CONSTRUCTION` defects |
| **Q2** | mechanism mix + A-vs-B contrast | **PASS** — all three group dominants identified, none a defect |
| **Q3** | diagnostic counterfactual | **PASS** — 20 units, diagnostic-upper-bound label, nothing applied |
| **Q4** | **non-interference** | **PASS — 71/71 identical to R2's frozen digests** (agreement 1.0) |
| **Q5** | soundness preservation | **PASS** — 71/71 verified and promoted; 0 spurious conflicts; 0 refusals carrying a judgment; 0 state leaks; 0 soundness violations |
| **Q6** | repeatability | **PASS — 71/71 identical semantic digests across 3 independent processes** |
| **Q7** | **Group C exact agreement** | **PASS — 36 of 36**, zero disagreements |
| null arm | 71/71 `Uncertain` | PASS |

Each endpoint was evaluated from `results/slic_r3_run_authorized/` alone. No endpoint consulted
the original run.

## 3. Results — all three groups reported independently

| group | n | dominant mechanism | fraction | Wilson 95% | R2 cause retained | counterfactual flips |
|---|---:|---|---:|---|---|---:|
| **A — core** | 20 | `POLARITY_ASYMMETRY` | 100% | 83.9 – 100% | `NO_CANDIDATE_RULE` 20 | **20** |
| **B — contrast** | 15 | `NO_INFERENCE_ROUTE` | 100% | 79.6 – 100% | `NO_CANDIDATE_RULE` 15 | 0 |
| **C — control** | 36 | `DERIVED` | 100% | — | `COMPLEMENT_DERIVED` 34, `DERIVED` 2 | 0 |

Population-level mechanism distribution: `DERIVED` 36 (50.7%, Wilson 39.3–62.0%) ·
`POLARITY_ASYMMETRY` 20 (28.2%, 19.0–39.5%) · `NO_INFERENCE_ROUTE` 15 (21.1%, 13.2–32.0%) ·
**`RULE_BODIES_UNSATISFIED` 0** · **`CHAIN_CONSTRUCTION` 0** · unclassified 0.

The three candidate explanations remain separable: **candidate discovery** (15), **polarity
asymmetry** (20), and **neither rule satisfaction nor chain construction** (0 and 0).

## 4. The counterfactual (diagnostic upper bound)

**20 of 71 units (28.2%, Wilson 95% 19.0–39.5%) would carry a different judgment if the blocking
premises were available**, all 20 in Group A. The production kernel was not modified, nothing was
re-run with altered inputs, and no answer was changed (Q4 proves the mechanism is untouched).
This remains a **diagnostic upper bound**, not a demonstrated accuracy improvement.

## 5. What is preserved, and what is not claimed

- The original R3 evidence in `results/slic_r3_run/` is **byte-identical** (all eight evidence files
  re-verified after this repeat), and its authorization status is **UNRESOLVED**.
- R1, R2 and the V6 freeze are untouched.
- **No production modification is justified yet.** The conservative behaviour R1 demonstrated is
  unchanged.
- **No claim of improved production accuracy, unified cognition, substrate contribution,
  autonomous learning or general recursive reasoning.**
- **The successor experiment (a possible R4) is not authorized.** The question — can SLIC discover
  and evaluate complementary inference routes without sacrificing R1's conservative soundness? —
  remains open.
- Group A was *selected* as the negated failures whose complement has candidate rules, so
  `POLARITY_ASYMMETRY` there is guaranteed by the selection criterion. This confirms the
  classification; it does not establish prevalence in an unselected population.

## 6. Reproducibility against the original run — reported separately, and not an endpoint

This section is a **comparison**, not an endpoint. The two evidence sets were read independently
and never merged. Artefact: `results/slic_r3_run_authorized/reproducibility_vs_original.json`.

| compared field | identical |
|---|---|
| unit id set | **identical** (71 = 71) |
| `semantic_certificate_digest` | **71 / 71** |
| `polarity_mechanism` | **71 / 71** |
| `answer` · `judgment` · `classification` | **71 / 71** each |
| `r2_cause_retained` | **71 / 71** |
| `verification_status` · `reason_code` · `promotion_digest` | **71 / 71** each |
| `certificate_digest` (raw) | **42 / 71** — see below |

**The 29 raw-digest differences are fully telemetry-attributable, and that attribution is computed
from the evidence rather than assumed.** Across the whole population the only metric fields that
differ between the two runs are `elapsed_cpu_seconds` and `certificate_bytes`; **zero** units
differ in the raw digest without one of those telemetry fields differing. The mechanism is in the
kernel's source: `semantic_certificate_view` nulls `elapsed_cpu_seconds` and `peak_memory_bytes`
and recomputes `certificate_bytes`, so the **semantic** digest is telemetry-normalised while the
**raw** digest hashes the certificate exactly as emitted, telemetry included. The two digests
answer different questions, and the repeat reproduces every logical result exactly.

**This agreement does not change the original run's UNRESOLVED status, and it was not used to
satisfy any endpoint.**

## 7. Preserved artefacts

| file | sha256 |
|---|---|
| `diagnostics_pass1.json` | `49ec14b3e2451fe1…` |
| `diagnostics_pass2.json` | `0faaea18cae433f4…` |
| `diagnostics_pass3.json` | `f8b1fe4fe4c12d00…` |
| `null_frozen.json` | `b1c464ebf5aa21de…` |
| `non_interference.json` | `c70d01994b50e6b5…` |
| `repeatability.json` | `ed951ead873bc746…` |
| `execution_log.json` | `cb3c276c8f113bdb…` |
| `analysis.json` | `d83457b0eb8210c0…` |
| `reproducibility_vs_original.json` | `8d3607795bfd26a5…` |

The execution log records `labels_read_in_this_process: false`, `external_prover_or_llm: false`,
`n_independent_executions: 3` and `inc5_discharged: true`.
