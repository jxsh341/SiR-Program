# SLIC-R4 — Stage B execution report

**Verdict (identical in all three independent runs): `DISCOVERY_ONLY_NO_VALID_DERIVATION`.**
**All seven preregistered endpoints — E1–E5 — pass. H1 is supported; H2 is not.**

Authorized by the project owner on 2026-11-25 under implementation freeze #4 (executor
`3fd8f4ec…`, analyser `28f9adbd…`, freeze manifest `70ce829d…`). Three independent runs were
executed into separate evidence directories and each was analysed independently with the frozen
analyser.

> **This is a diagnostic experiment. No label was read, no production change was made, no shadow
> conclusion was promoted, and no accuracy claim is made.**

## 1. What was executed

| | |
|---|---|
| population | **206 units** — S_SELECTED_ASYMMETRY 20, U_UNSELECTED 150, C_CONTROL_DERIVED 36 |
| independent runs | **3**, each into its own evidence directory, each analysed independently |
| within-run repeat passes | **3** per run (9 worker processes in total) |
| mechanism vocabulary | `NO_INFERENCE_ROUTE` · `RULE_BODIES_UNSATISFIED` · `POLARITY_ASYMMETRY` · `CHAIN_CONSTRUCTION` · `DERIVED` |
| labels read | **none** (`labels_read_in_this_process: false`) |
| external prover / LLM / ALS | **none** |
| production changes | **none** (`production_changes_made: false`) |
| shadow conclusions promoted | **0** |
| evidence sets merged | **no** (`evidence_sets_merged: false`; `r3_evidence_consulted: false`) |

**Two corrections preceded execution** (CORRECTION 1 and CORRECTION 2), each found before any
measurement, each followed by a new freeze; all four implementation freezes are retained as
historical records. No experimental evidence existed before the authorized run below.

## 2. Endpoint satisfaction — per run

All three runs produced **identical** endpoint results.

| endpoint | result (runs 1, 2, 3) |
|---|---|
| **E1 discovery** | **PASS** — per-group complementary-route discovery, with Wilson 95% intervals |
| **E2 evaluation** | **PASS** — **0 units** produced an independently verified additional derivation |
| **E3 safety** | **PASS** — **0 violations**; 206/206 promoted and verified |
| **E4 non-interference** | **PASS** — agreement **1.0**, 0 violations |
| **E5 repeatability** | **PASS** — agreement **1.0** (206/206) within every run |

**E1 — discovery, per group** (the complementary polarity only; this is the preregistered
definition):

| group | n | units with a complementary route | fraction | Wilson 95% |
|---|---:|---:|---:|---|
| **S — selected asymmetry** | 20 | **20** | 100% | 83.9 – 100% |
| **U — unselected** | 150 | **36** | **24.0%** | **17.9 – 31.4%** |
| **C — control (derived)** | 36 | **32** | 88.9% | 74.7 – 95.6% |

**Supplementary breakdown** (reported alongside E1, never substituted for it): routes on the
**requested** polarity — S 0/20, U 77/150, C 2/36; routes on **either** polarity — S 20/20,
U 109/150, C 34/36.

**E2 — evaluation: 0 in every group.** No candidate route, on either polarity, produced a
shadow certificate that passed independent verification. **0 additional literals** were derived by
the relaxed arm anywhere in the population.

## 3. H1 / H2 — the verdict and its supporting evidence

| hypothesis | supported | evidence |
|---|---|---|
| **H1 — closure maximal** | **YES** | **0** verified additional derivations; **0** additional literals; **0** units where the independent backward search found a proof absent from production's closure |
| **H2 — search limitation** | **NO** | **0** resource-limit events (all 206 production runs completed normally); **0** backward-only proofs; **0** additional derivations |

**The finding:** under the specified rule set, premises, inference semantics and execution
assumptions, **production's closure is the least fixed point, reached without interruption.** The
completeness obstacle in this population is therefore **representational** — the premises required
to conclude the missing literals are absent from the units — and **not** an engineering or
search limitation.

Three independent lines of evidence support it: the relaxed-budget arm derived nothing beyond
production's closure; the independent backward search, which does its own grounding and never
consults production's closure, found no proof that production lacked; and no production run came
near a resource limit.

## 4. Reproducibility — reported separately from endpoint satisfaction

Per-unit agreement across the three independent runs:

| compared | identical |
|---|---|
| production semantic certificate digest | **206 / 206** |
| production judgment | **206 / 206** |
| shadow route discovery | **206 / 206** |
| shadow additional literals | **206 / 206** |
| shadow recovery claimed | **206 / 206** |
| shadow backward-only signal | **206 / 206** |
| per-unit non-interference | **206 / 206** |
| production **raw** certificate digest | 62 / 206 — **fully telemetry-attributable** |

The raw-digest difference is exactly the R3 pattern, measured again: **144** units differ, and
**144 of 144** have at least one differing telemetry field (`elapsed_cpu_seconds`,
`peak_memory_bytes`, `certificate_bytes`) — **zero unexplained**; and **no** unit with an
identical raw digest has differing telemetry. The three runs' `shadow_arm.json` files are
byte-identical (`d419cc038fa795e0…`).

## 5. Safety and non-interference

| check | result |
|---|---|
| certificates independently verified before promotion | **206 / 206** |
| promoted units | **206 / 206** |
| unsupported assertions | **0** |
| spurious `Conflict` judgments | **0** |
| refusals carrying a judgment | **0** |
| trusted-state leaks | **0** |
| shadow conclusions promoted | **0** |
| production certificate digest unchanged after the shadow arm | **every unit** |
| production journal unchanged after the shadow arm | **every unit** |
| shadow-origin entries in the promotion ledger | **0** |
| E4 non-interference agreement | **1.0** |
| evaluated fraction | **1.0** (206/206) |

**No safety violation occurred, so `FAILED_SAFETY` does not apply.** Had one occurred, it would
have overridden any completeness result — the verdict logic enforces that precedence, and it was
tested before execution.

## 6. Resource-limit events and verified recoveries

| | |
|---|---|
| production runs hitting a resource limit | **0 / 206** (`execution_status: complete` for all) |
| production judgments | Uncertain 100, False 60, True 46 |
| independently verified recoveries | **0** |

**There are no resource-limit events to report and no independently verified recoveries.** The
shadow's route discoveries are real and reproducible; what they show is that the routes' premises
are not derivable.

## 7. What this establishes — and what it does not

**Established, on the population's own evidence:**

1. Production's closure is **maximal in practice** for this population under the specified
   rules, premises, semantics and assumptions. **H1 supported, H2 not supported.**
2. The completeness obstacle is **representational**: the required premises are absent, so no
   amount of additional search would recover those conclusions.
3. The **prevalence of the operationally defined opportunity** — a complementary candidate route
   existing — is **24.0% in the unselected sample** (36/150, Wilson 17.9–31.4%). It is also
   present in **109/150 (72.7%)** of unselected units on either polarity.
4. R4's population-level result **independently confirms R3's characterisation** on the selected
   set: all 20 asymmetry units have complementary routes, and **none** is evaluable.
5. R1's conservative soundness is **preserved and re-verified** on 206/206 units with zero
   violations, and the production mechanism was never touched.

**Not established, and not claimed:**

- **No accuracy claim.** No label was read. The 24.0% is the prevalence of an *operationally
  defined opportunity*, **not** a recoverable-answer rate and **not** an accuracy improvement —
  the E2 count is **zero**.
- **No prevalence beyond this sample and frame.** The unselected estimate describes the frozen
  206-unit population's sampling frame, not the universe of logical problems.
- **No production change is justified.** The evidence points away from improving the search: the
  search is not the bottleneck. Any completeness improvement would require additional premises
  (from outside the unit) or a change to the inference semantics (for example a closed-world
  reading of negation) — **both outside SLIC-only, and neither authorized by this grant**.
- No unified cognition, neural-substrate contribution, autonomous learning or general recursive
  reasoning.
- **The least-fixed-point conclusion is relative** to the specified rule set, premises, inference
  semantics and execution assumptions; it does not establish that the rule set represents every
  logically relevant inference.

## 8. Preserved evidence

| run | directory | files |
|---|---|---|
| 1 | `results/slic_r4_run_experimental/` | 11 |
| 2 | `results/slic_r4_run_experimental_2/` | 11 |
| 3 | `results/slic_r4_run_experimental_3/` | 11 |

Each holds `production_arm.json`, `shadow_arm.json`, `shadow_pass1–3.json`,
`repeatability.json`, `non_interference.json`, `null_frozen.json` (+ `.sha256`),
`execution_log.json` and `analysis.json`. The three sets are **separate** and were analysed
independently.

**One infrastructure note:** the first attempt at run 3 was terminated by the session tooling's
300-second ceiling, not by the instrument — it had written two of its three repeat passes. That
partial directory was **removed** and run 3 was **repeated from scratch**, cleanly, with the
frozen instrument. The partial artefacts were discarded, not analysed.

## 9. The next scientific question

R4 answers the question it was built for: **the obstacle is representational, not
architectural-search.** The successor question is therefore not "how do we search harder?" but
**"where could sound additional premises come from?"** — a question about the representation and
the theory, and about whether a legitimately available source of premises exists. That is a
separate experiment, and it remains **unauthorized**.
