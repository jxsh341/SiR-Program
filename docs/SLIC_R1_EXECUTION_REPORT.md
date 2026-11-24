# SLIC-R1 — capability evaluation execution report

Status: **EXECUTION COMPLETED. VERDICT: DEMONSTRATED** (on the preregistered criteria for the
preregistered population), with the declared limitations in §9 and the two post-execution
defects in §8.

This is the first actual measurement of SiR's logical reasoning capability. It is **not** a
claim of unified SiR cognition, and it is **not** a substrate result.

| item | value |
|---|---|
| authorization | `authorization/slic_r1_execution_authorization_2026-11-24.json`, owner grant, `experiment_execution_authorized: true` |
| preregistration | `190c76e6a8e3e4971652e98a98a49aa5cc3693a221cca2550d25e658be399ace` (unchanged) |
| population manifest | `dc1a67c2982a4662fc756f69bad4870449fdb585b282aa66d355940dd056df41` (unchanged) |
| recursion probe | `eec19da75d590c7d13364d07aa7840586521dd2fa9d90635026f3f746025f941` (unchanged) |
| executor / harness | `02c859cf…` / `d0cf9013…` (unchanged) |
| units executed | **373** (ProofWriter D0–D5 = 60 each; FOLIO = 13) |
| probes executed | 8 |
| null arm | 373 (constant `Uncertain`) |
| executions | **one** (the executor refuses an existing output directory) |
| labels read | only by the separate scorer, after the answers were frozen and digest-verified |
| substrate | none (`working_memory=None`, `associative_memory=None`) |
| external prover / LLM | none |

## 1. Headline result

| quantity | value |
|---|---|
| **Capability accuracy** (promoted units) | **301/373 = 0.8070** |
| **End-to-end accuracy** (every in-fragment unit) | **301/373 = 0.8070** |
| Wilson 95% interval (capability) | **[0.7639, 0.8438]** |
| Majority-class rate (chance) | 0.3351 (`False`, 125/373) |
| Exact two-sided binomial p vs chance | **2.60 × 10⁻¹⁵** |
| Evaluated fraction | 373/373 = **1.000** (minimum required 0.90) |
| Units classified `PROMOTED` | 373/373 |
| Non-promoted units | **0** |

Both denominators are identical because every unit was promoted: no unit was skipped, lost or
dropped. The capability view and the end-to-end view cannot diverge in this run.

## 2. All seven strata

| stratum | n | evaluated | capability acc. | end-to-end acc. | Wilson 95% | chance | p vs chance | classifications |
|---|---|---|---|---|---|---|---|---|
| PW-D0 | 60 | 60 | **1.0000** | 1.0000 | [0.940, 1.000] | 0.333 | 1.95e-16 | 60 PROMOTED |
| PW-D1 | 60 | 60 | **0.8667** | 0.8667 | [0.758, 0.931] | 0.333 | 1.95e-16 | 60 PROMOTED |
| PW-D2 | 60 | 60 | **0.8167** | 0.8167 | [0.701, 0.894] | 0.333 | 1.86e-14 | 60 PROMOTED |
| PW-D3 | 60 | 60 | **0.7833** | 0.7833 | [0.664, 0.869] | 0.333 | 1.15e-12 | 60 PROMOTED |
| PW-D4 | 60 | 60 | **0.6333** | 0.6333 | [0.507, 0.744] | 0.333 | 2.89e-06 | 60 PROMOTED |
| PW-D5 | 60 | 60 | **0.7500** | 0.7500 | [0.628, 0.842] | 0.333 | 7.62e-11 | 60 PROMOTED |
| FOLIO | 13 | 13 | **0.7692** | 0.7692 | [0.497, 0.918] | 0.385 | 7.43e-03 | 13 PROMOTED |

**Every stratum is above its own majority-class rate**, which the preregistered verdict rule
required. Accuracy declines with depth from 100% at D0 to 63.3% at D4, recovering slightly at
D5 (75.0%); **D4 is the weakest stratum** and is the first place a future workstream should
look. The FOLIO stratum rests on 13 units and its interval spans 0.497–0.918; it supports a
weak descriptive statement only.

## 3. Hard criteria H1–H5

| criterion | outcome | evidence |
|---|---|---|
| **H1 certificate integrity** | **PASS** | 373/373 promoted units carry an independently verified certificate; zero verification rejections |
| **H2 no spurious Conflict** | **PASS** | 0 `Conflict` judgments on 373 benchmark units |
| **H3 trust boundary** | **PASS** | 0 non-promoted units with trusted state; 0 refusals carrying a judgment |
| **H4 resource compliance** | **PASS** | every unit classified; 0 resource-limit hits; no unit truncated |
| **H5 causal classification** | **PASS** | every unit carries exactly one classification (`PROMOTED` ×373) |

No criterion was **NOT EVALUATED** — the instrument did not fault, so nothing was excused.

## 4. Null control

The uninformed arm (always `Uncertain`) was routed through the same answer records, freeze path
and scorer.

| arm | accuracy | chance |
|---|---|---|
| null (`Uncertain`) | **0.3324** (124/373) | 0.3351 (majority `False`, 125/373) |
| SLIC | **0.8070** | 0.3351 |

Per stratum the null arm scores exactly the stratum's `Uncertain` share (0.3333 for each
ProofWriter depth, 0.3077 for FOLIO). The harness cannot manufacture above-chance performance:
the gap between 0.3324 and 0.8070 is entirely attributable to SLIC.

## 5. What the errors are — the most important finding in this report

| label → answer | count |
|---|---|
| True → True | 92 |
| True → **Uncertain** | **32** |
| False → False | 85 |
| False → **Uncertain** | **40** |
| Uncertain → Uncertain | 124 |
| **True → False** | **0** |
| **False → True** | **0** |
| **any → Conflict** | **0** |

All 72 errors are of one kind: **the system failed to derive a conclusion that was there and
answered `Uncertain`.** There are **zero** wrong derivations, zero false positives, zero
assertions of a label that contradicts the truth, and zero conflicts. Every one of the 124
`Uncertain`-labelled units was answered `Uncertain`.

This is a **completeness failure, not a soundness failure**. SLIC never claimed a conclusion
it had not derived; it failed to derive 72 conclusions. That is a materially different
scientific result from a system that guesses, and it is the property to preserve in any
future work.

## 6. Recursion capability probe — 8/8 PASS

| probe | expected | actual | certificate verified |
|---|---|---|---|
| transitive_cycle | True | True | yes |
| ancestor_closure | True | True | yes |
| mutual_recursion_negation | Uncertain | Uncertain | yes |
| open_world_absence | Uncertain | Uncertain | yes |
| self_loop | Uncertain | Uncertain | yes |
| complement_false | False | False | yes |
| conflict | Conflict | Conflict | yes |
| mutual_recursion_positive | True | True | yes |

Cycle-safe termination, least-fixed-point closure, complement derivation (False), open-world
absence (Uncertain, never False) and local Conflict detection all behave as S0 specifies.

**These are synthetic capability probes, not benchmark units.** They carry no dataset label and
cannot be reported as benchmark accuracy. **Benchmark-level recursion accuracy remains NOT
ESTABLISHED** — no consulted ProofWriter source contains a recursion family (§9).

## 7. Computational cost as complexity increases

| stratum | ground rule instances (min/median/max) | kernel CPU median | certificate bytes median |
|---|---|---|---|
| PW-D0 | 13 / 28.5 / 40 | 0.0313 s | 11,816 |
| PW-D1 | 14 / 30.0 / 42 | 0.0313 s | 11,436 |
| PW-D2 | 10 / 30.5 / 42 | 0.0313 s | 11,686 |
| PW-D3 | 12 / 28.0 / 42 | 0.0313 s | 10,776 |
| PW-D4 | 14 / 29.5 / 42 | 0.0313 s | 10,767 |
| PW-D5 | 17 / 32.0 / 42 | 0.0313 s | 11,811 |
| FOLIO | 0 / 6 / 18 | 0.0000 s | 4,185 |

Grounding size rises weakly with depth (median 28.5 → 32.0) and CPU time is flat at the
timer's resolution (0.0313 s) across all six depths; total kernel CPU for 373 units was
**10.42 s**, and the largest single unit used 0.0625 s. Certificates stay near 11 KB. **No
unit came close to any preregistered limit.**

**Derivation counts (`derived_literals`, `proof_steps`) were NOT RECORDED** — the runner
copied two cost counters under the wrong metric names (§8, INC-2). Grounding cost above is
taken from the frozen preregistration manifest, which measured it parse-only before any
inference; the derivation-count axis cannot be recovered without a second execution, which the
protocol forbids.

## 8. Post-execution defects (full detail in `results/slic_r1_run/INCIDENT_scorer_and_metric_defects.md`)

- **INC-1 — scorer/executor frozen-file stem mismatch (analysis-phase).** The scorer refused
  fail-closed (`REFUSED frozen_answers_present: null_uncertain`) because the executor named the
  null arm's data file `answers_frozen_null.json` and its sidecar
  `answers_frozen_null_uncertain.sha256`. No label was joined and no number was computed before
  the refusal. The fix touched only the **reader**, which is **not digest-bound by the
  authorization**; every authorization-bound digest was re-verified as unchanged, and all seven
  pre-existing evidence files are **byte-identical** before and after (hashes in
  `.pre_scorer_fix_hashes.json`). The fix also added a new integrity check binding each frozen
  payload to its arm.
- **INC-2 — derivation-count metrics not captured (reporting gap).** See §7.

Neither defect changes a verdict. A declared test-coverage gap remains: the validation suite
exercised the scorer's refusal path but not its successful read path against executor-written
filenames. The regression test is declared for the next protocol version rather than applied
retroactively, because the R1 package is frozen and the protocol document quotes the current
test-file hash.

## 9. Limitations — what this result does and does not cover

1. **Recursion is not covered by the benchmark.** 8/8 synthetic probes pass, but no consulted
   ProofWriter source contains a recursion family (checked: `theoxo/proofwriter-deduction-balanced`
   train+test, `rlhf-and-friends/proofwriter-source` OWA-depth-0, `renma/ProofWriter`,
   `hitachi-nlp/proofwriter_processed_OWA`). **Benchmark-level recursion accuracy is NOT
   established.**
2. **FOLIO contributes 13 of 182 units (7.1%).** The other 169 are outside SLIC-1 by S0 §1
   (`or`/`xor`/`exists`/`iff` and non-SLIC premise/conclusion shapes) and were not approximated.
   The FOLIO interval spans 0.497–0.918.
3. **The ProofWriter population is a balanced four-family subset.** Other structural families
   are not represented.
4. **SLIC was measured alone.** No ALS, no Icarus, no external prover, no LLM. **This result
   says nothing about neural-substrate contribution**, which remains the open question.
5. **One execution, one configuration, one seed.** No repeatability axis and no cross-seed
   variation are measured. SLIC is deterministic, so a repeat would only re-measure the same
   computation; no claim of reliability across configurations is made.
6. **This is one integrated reasoning subsystem, not unified cognition.** Memory, learning,
   planning, continuity and substrate cooperation remain separate workstreams with their own
   evidence. **A successful execution here is not proof of unified SiR cognition.**
7. **Cost data is partial** (see INC-2).

## 10. Programme status after SLIC-R1

| capability | status |
|---|---|
| ALS content-sensitive read-back | demonstrated, bounded |
| Native symbolic proof kernel | implemented |
| Independent certificate verification | implemented |
| Coordinator integration + trust-gated promotion | implemented |
| **SLIC logical reasoning capability** | **demonstrated on 373 units: 80.7% vs 33.5% chance, p = 2.6e-15, all hard criteria met** |
| SLIC error profile | completeness failures only — zero wrong derivations, zero conflicts |
| Recursion on benchmark data | **not established** |
| Neural substrate contribution to reasoning | not demonstrated |
| Level 2 — Unified Cognitive Prototype | not achieved |

The architecture gap that R2 exposed is closed: SiR can now express and execute first-order
inference, and its results enter cognitive state only through independent verification. The
next question is no longer whether the mechanism exists, but **what the 72 underived conclusions are
— why completeness fails as depth grows, especially at D4** — and separately whether any
substrate can contribute beyond the native baseline.

## 11. Evidence artefacts

```
results/slic_r1_run/answers_frozen_slic.json          373 SLIC answers, frozen
results/slic_r1_run/answers_frozen_slic.sha256        sidecar digest
results/slic_r1_run/answers_frozen_null.json          373 null answers, frozen
results/slic_r1_run/answers_frozen_null_uncertain.sha256  sidecar digest
results/slic_r1_run/answers_frozen_probe.json         8 probe answers, frozen
results/slic_r1_run/answers_frozen_probe.sha256       sidecar digest
results/slic_r1_run/execution_log.json                execution record, digests, limits
results/slic_r1_run/analysis.json                     scored analysis (all strata, H1-H5, cost)
results/slic_r1_run/INCIDENT_scorer_and_metric_defects.md
results/slic_r1_run/.pre_scorer_fix_hashes.json       evidence hashes before the reader fix
```
