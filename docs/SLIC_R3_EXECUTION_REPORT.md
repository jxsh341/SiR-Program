# SLIC-R3 — execution report (polarity-aware derivation analysis)

> ## ⚠ AUTHORIZATION STATUS: UNRESOLVED — this is an EXECUTED BUT AUTHORIZATION-UNRESOLVED DIAGNOSTIC
>
> The owner **declined to ratify the INC-6 executor re-bind** as covered by the original
> authorization. The instrument that ran was `executor_sha256 4f6e99cb…`; the grant named
> `519e2ce7…`. **Semantic equivalence is not authorization equivalence.**
>
> The scientific characterisation below stands as a **diagnostic** result. It is **not** an
> authorized experimental result of the SiR programme, and the verdict may not be reported as
> one. All evidence is retained byte-for-byte and is not altered.
>
> See `results/slic_r3_run/AUTHORIZATION_STATUS.json` (the authoritative status record) and the
> owner's decision in `docs/SIR_DECISIONS_REGISTER.md` D23.

**Scientific verdict (conditional on the authorization question above):
`COMPLETENESS_OBSTACLES_CHARACTERIZED`. All seven preregistered endpoints passed.**

Authorized by the project owner on 2026-11-25 under `slic-r3-v1` (preregistration
`a9e537ec…`, manifest `78be0b49…`). Executed 2026-11-25 under authorization
`authorization/slic_r3_execution_authorization_2026-11-25.json`.

**Two deviations occurred and are recorded in full below and in
`results/slic_r3_run/INCIDENTS_and_DEVIATIONS.md`: INC-6 (the bound executor crashed before
any measurement; one-line crash fix, digest re-bound and journalled) and INC-7 (the analyser
could not group the records; fixed in the non-bound reader, with every evidence file verified
byte-identical afterwards).**

## 1. What was executed

| | |
|---|---|
| population | **71 units** — A_CORE 20, B_CONTRAST 15, C_CONTROL 36 |
| mechanism vocabulary | `NO_INFERENCE_ROUTE` · `RULE_BODIES_UNSATISFIED` · `POLARITY_ASYMMETRY` · `CHAIN_CONSTRUCTION` · `DERIVED` |
| independent executions | **3** (separate processes, each verifying the authorization itself — INC-5 discharged) |
| labels read | **none** (`labels_read_in_this_process: false`) |
| external prover / LLM | **none** (`external_prover_or_llm: false`) |
| production mechanism | **untouched** (proved by Q4) |

## 2. Endpoints

| id | endpoint | result |
|---|---|---|
| **Q1** | polarity characterisation | **PASS** — 71/71 classified, **0 unclassified**, **0** `CHAIN_CONSTRUCTION` defects |
| **Q2** | mechanism mix per group + A-vs-B contrast | **PASS** — every group's dominant mechanism identified, none a defect |
| **Q3** | diagnostic counterfactual | **PASS** — 20 units, labelled a diagnostic upper bound; no mechanism changed |
| **Q4** | **non-interference** | **PASS — 71/71 identical to R2's frozen digests** (agreement 1.0) |
| **Q5** | soundness preservation | **PASS** — 71/71 verified and promoted; 0 spurious conflicts; 0 refusals carrying a judgment; 0 state leaks; 0 certificate-soundness violations |
| **Q6** | repeatability | **PASS — 71/71 identical semantic digests across 3 independent processes** |
| **Q7** | **Group C exact agreement** | **PASS — 36 of 36**, zero disagreements |
| null arm | 71/71 `Uncertain` | PASS |

## 3. Results — all three groups reported independently

### Mechanism distribution (n = 71)

| mechanism | n | fraction | Wilson 95% |
|---|---:|---:|---|
| `DERIVED` | 36 | 50.7% | 39.3 – 62.0% |
| `POLARITY_ASYMMETRY` | 20 | 28.2% | 19.0 – 39.5% |
| `NO_INFERENCE_ROUTE` | 15 | 21.1% | 13.2 – 32.0% |
| `RULE_BODIES_UNSATISFIED` | 0 | — | — |
| `CHAIN_CONSTRUCTION` (defect) | **0** | — | — |
| unclassified | **0** | — | — |

### Per group

| group | n | dominant mechanism | fraction | Wilson 95% | R2 cause retained | counterfactual flips |
|---|---:|---|---:|---|---|---:|
| **A — core** | 20 | `POLARITY_ASYMMETRY` | 100% | 83.9 – 100% | `NO_CANDIDATE_RULE` 20 | **20** |
| **B — contrast** | 15 | `NO_INFERENCE_ROUTE` | 100% | 79.6 – 100% | `NO_CANDIDATE_RULE` 15 | 0 |
| **C — control** | 36 | `DERIVED` | 100% | — | `COMPLEMENT_DERIVED` 34, `DERIVED` 2 | 0 |

**The three candidate explanations are separated, as required:**

- **candidate discovery** (`NO_INFERENCE_ROUTE`) — **15 units**: no rule of either polarity could
  produce the requested literal. For these the R2 reading stands in both polarities.
- **polararity asymmetry** (`POLARITY_ASYMMETRY`) — **20 units**: the requested polarity has no
  candidates, its complement does. R2's `NO_CANDIDATE_RULE` label here was a consequence of the
  analyser's single-polarity search, **not** of the theory's content.
- **rule satisfaction** (`RULE_BODIES_UNSATISFIED`) — **0 units**: no unit in this population has
  candidate rules for the requested polarity whose bodies are underivable. The obstacle is
  therefore **not** unfulfilled rule conditions.
- **chain construction** (`CHAIN_CONSTRUCTION`) — **0 units**: no consistency defect was found
  anywhere in the population.

### The corrected R2 figure, independently confirmed

R2's report and incident note said "for **25** of those 35" negated-query failures the
complement has candidate rules; the corrected figure is **20 of 35**. R3 measured it a second
time, by a different route (the polarity module rather than R2's diagnostics module), and found
**exactly 20** — Group A_CORE is 20 units, drawn from the 35 negated-query failures that R2
classified `NO_CANDIDATE_RULE`. The other **15** have no candidate rules in either polarity.

The partition of R2's 35 `NO_CANDIDATE_RULE` failures is therefore:

```
35 negated-query failures
├── 20  complement HAS candidate rules   → POLARITY_ASYMMETRY
└── 15  complement has NO candidate rules → NO_INFERENCE_ROUTE
```

## 4. The counterfactual (diagnostic upper bound)

**20 of 71 units (28.2%, Wilson 95% 19.0 – 39.5%) would carry a different judgment if the
blocking premises were available.** All 20 are Group A units; Groups B and C contribute none.

This is a **DIAGNOSTIC UPPER BOUND ONLY**. It does **not** establish that any change to the
production mechanism could realise that gain: the complement's candidate rules exist, but their
bodies are not derivable from the represented state, so the gain is contingent on premises that
the current theory does not supply. The production kernel was not modified, nothing was re-run
with altered inputs, and no answer was changed (Q4 proves the mechanism is untouched).

## 5. What R3 does and does not establish

**Established.**

1. The 35 negated-query failures **partition cleanly** into two mechanisms, and the partition
   is stable: 20 polarity-asymmetry, 15 with no inference route, **zero** rule-satisfaction
   cases, **zero** chain-construction defects, **zero** unclassified.
2. R2's `NO_CANDIDATE_RULE` classification of the 20 core units was **instrument-relative**:
   the instrument did not examine the complementary polarity, and a polarity-aware examination
   shows candidate rules exist there. R2's taxonomy and results are **not** rewritten; this is a
   separate, additive measurement.
3. The polarity-aware instrument is **exact on the controls**: 36/36 agreement with R2, with
   zero disagreements — the required exact agreement, not a percentage.
4. The production mechanism is **provably unchanged**: 71/71 semantic certificate digests
   identical to R2's frozen record across three independent processes.

**Not established, and not claimed.**

- **No architectural conclusion is drawn from the dominant mechanism.** Group A was *selected*
  as the negated failures whose complement has candidate rules, so `POLARITY_ASYMMETRY` in that
  group is guaranteed by the selection criterion. R3 therefore **confirms** that the selection
  criterion is exactly the asymmetry condition — with zero exceptions — and does **not**
  *discover* asymmetry in an unselected population.
- **No improved production accuracy is claimed.** Nothing was changed in the kernel, the trust
  gate or the refusal conditions; the conservative behaviour R1 demonstrated is unchanged.
- **No unified cognition, substrate contribution, autonomous learning or general recursive
  reasoning is claimed.** Recursion coverage remains unresolved: no consulted ProofWriter source
  contains a recursion family.
- The counterfactual does not establish *what* would make those 20 derivable, only that the
  blocking condition is the absence of premises for the complementary polarity's rules.

## 6. Boundaries honoured

- R1, R2, the V6 freeze, the population, the taxonomy and the preregistration are **untouched**
  (digests re-verified after execution).
- The R2 runner was **imported unchanged**; Q4 proves it.
- The counterfactual is an **analysis only**; it entered no trusted state.
- All raw certificates, candidate-rule evidence, counterfactual classifications, execution logs
  and digest records are preserved in `results/slic_r3_run/`.
- Inconclusive and unclassifiable cases: **there were none** — 71/71 classified, 0 defects,
  0 resource-limit events, 0 malformed certificates, evaluated fraction 1.0.

## 7. Preserved artefacts

| file | sha256 |
|---|---|
| `diagnostics_pass1.json` | `fa87ff916be87cf9…` |
| `diagnostics_pass2.json` | `99820d9bee24b0d4…` |
| `diagnostics_pass3.json` | `7d24f020fb264cb1…` |
| `null_frozen.json` | `b1c464ebf5aa21de…` |
| `non_interference.json` | `c70d01994b50…` |
| `repeatability.json` | `a6d1d76ef748…` |
| `execution_log.json` | `f5fcb0e57717…` |
| `analysis.json` | the analyser's output (regenerated after the INC-7 reader fix) |
| `.pre_analyzer_fix_hashes.json` | every evidence file's hash **before** the INC-7 fix |

## 8. The open question this leaves

R3 shows the completeness obstacle in these 20 units is **not** an unfulfilled rule condition
and **not** a chain-construction defect: it is that the requested literal has no rule at all,
while its complement does, and that complement's rules lack derivable premises. That is a
statement about the **representation and the theory**, not yet about the search. Whether a
production-side change could exploit the complement without weakening soundness is the question
a successor experiment would have to test — and it would have to preserve the conservative
refusal behaviour that R1 established and R3 re-verified.
