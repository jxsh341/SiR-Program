# SLIC-R3 — polarity-aware derivation analysis (protocol)

Status: **PROTOCOL FROZEN, HARNESS BUILT AND VALIDATED. EXECUTION NOT AUTHORIZED.**
Machine-readable source of truth: `results/slic_r3_protocol/PREREGISTRATION.json`
sha256 `a9e537ec63531364818dc8c7771298130a9ed3840f2d97ca65f1e29ab31e9182`. Where prose and JSON could diverge, the JSON governs.

Unit manifest `78be0b49a278367f963aef4660c095d35a0c68fb77aa22785bd77582f8aee409` · provenance `710460c2b1330cd3ad699d77ed021c50eebbdfa3efd3f6fe9e75590357b136fc`.

## 1. The question

> When SLIC cannot derive a requested literal, does examining the **complementary polarity**
> reveal additional derivation opportunities, or explain the failure more accurately?

R2 decomposed the 72 failures with a frozen analyser that reasoned only about rules matching
the **query literal's** polarity. For the negated-query failures that produced
`NO_CANDIDATE_RULE` without ever examining the complement's rule set, the 79.2% figure
describes **the analyser's observable classification**, not the underlying distribution of
logical obstacles. R3 investigates that instrument limitation directly, and **changes
nothing in the production reasoning mechanism**.

## 2. A correction to the R2 record

Building R3's population surfaced an arithmetic error in the R2 report and incident note.
They stated "for **25** of those 35" negated-query failures the complement has candidate
rules. That figure conflated two denominators:

- **25** is the number of the **57** `NO_CANDIDATE_RULE` failures with complement candidates —
  comprising **20 negated-query** units and **5 positive-query** units whose complement is a
  negated literal and whose theory contains a negated-head rule.
- The correct figure for the **35 negated-query** failures is **20**.

Both measurement methods (R2's diagnostics module and R3's polarity module) agree on every
unit, so **no stored result, cause count or endpoint verdict changed** — only that
interpretive number was wrong. The correction is recorded visibly in
`docs/SLIC_R2_EXECUTION_REPORT.md`, `results/slic_r2_run/INCIDENTS_and_DEVIATIONS.md` and the
decisions register. **R2's taxonomy and results are not rewritten.**

## 3. Population — three preregistered groups

| group | n | what it is |
|---|---|---|
| **A — core** | **20** | the INC-4 population: negated-query failures **whose complement has candidate rules** |
| **B — contrast** | **15** | negated-query failures **whose complement has no candidate rules** |
| **C — control** | **36** | R2's negated-query **controls**, whose complement **was** derivable |
| total | **71** | |

Group A is the investigation target. Group B tests whether the obstacle is **candidate
discovery**. Group C is a positive control: a polarity-aware analysis must classify these
exactly as R2 did (`COMPLEMENT_DERIVED` / `DERIVED`), which is what makes the instrument's
behaviour on negated queries interpretable.

For the 15 Group-B units the R2 reading stands **in both polarities** — the conclusion has no
rule support of either sign.

## 4. The R3 mechanism vocabulary

Every unit receives exactly one mechanism, computed from the certificate:

**The vocabulary was revised during preparation, before any R3 result existed**, at the
reviewer's request, and each name now corresponds to exactly one situation:

| situation | mechanism | predicate | meaning |
|---|---|---|---|
| **A** | `NO_INFERENCE_ROUTE` | query ✗ / complement ✗ | **no available inference route** — neither polarity has candidate rules |
| **B** | `RULE_BODIES_UNSATISFIED` | query ✓ (and/or complement ✓) | **an inference route exists, but its conditions are not satisfied** — candidate rules exist and their bodies are NOT derivable |
| **C** | `POLARITY_ASYMMETRY` | query ✗ / complement ✓ | **the requested polarity has no candidates, its complement does** — the INC-4 case |
| defect | `CHAIN_CONSTRUCTION` | — | a candidate's body literals ARE derivable yet the head is absent from the closure — must occur **zero** times |
| non-failure | `DERIVED` | — | one of the two polarities is already in the closure |

Two naming problems were fixed rather than left ambiguous:

- `RULE_SATISFIED` → **`RULE_BODIES_UNSATISFIED`**: the old name read as a *successful*
  inference while describing *unsatisfied* bodies.
- `CANDIDATE_DISCOVERY` and `NO_CANDIDATE_EITHER` → **`NO_INFERENCE_ROUTE`**: they were two
  names for one situation.

The mapping is frozen as an explicit truth table over
`(query_has_candidates, complement_has_candidates)` and is checked by the validation suite:
three constructed situations must land on three **distinct** mechanisms, each agreeing with
the table.

## 5. Endpoints

| id | endpoint | success rule |
|---|---|---|
| **Q1** | polarity characterisation | exactly one mechanism per unit; none unclassified; `CHAIN_CONSTRUCTION` zero times |
| **Q2** | mechanism mix per group, with the A-versus-B contrast and Wilson intervals | Group A's dominant mechanism is identified and is **not** a defect mechanism |
| **Q3** | **diagnostic counterfactual**: would the judgment change if the blocking premises were available? | reported with its interval and explicitly labelled a **diagnostic upper bound**; no mechanism is changed |
| **Q4** | **non-interference**: R3's re-execution must reproduce R2's frozen semantic certificate digests exactly | agreement rate == 1.0 |
| **Q5** | soundness preservation: R1's and R2's properties re-verified | zero unsupported assertions, zero spurious Conflict, every certificate verified, every refusal carries `judgment=None` with no trusted state, zero defect certificates |
| **Q6** | repeatability: three independent process executions | agreement rate == 1.0 |
| **Q7** | **Group C exact agreement with R2** | **36 of 36 units** — every Group C unit classified `DERIVED` with a retained R2 cause of `DERIVED` or `COMPLEMENT_DERIVED`. A percentage threshold is **not** acceptable here |

**Q4 is what makes Q3 safe.** R3 imports R2's production runner **unchanged**; the
non-interference endpoint proves that the reasoning mechanism was not modified, so the
counterfactual is an analysis artefact and never an intervention.

Verdicts: `COMPLETENESS_OBSTACLES_CHARACTERIZED` (Q1–Q7) · `PARTIAL` · `NOT_DEMONSTRATED` ·
`NOT_EVALUATED` (instrument fault, never FAIL) · `INCONCLUSIVE` (< 90% evaluated).

### Binding requirements

R1 integrity unchanged · R2 integrity unchanged · population exactly **71** units · label
isolation preserved · the R2 production runner **imported unchanged** · the counterfactual is
an analysis only · certificate digests agree **exactly** with R2 (Q4) · **Group C agrees
exactly: 36/36** (Q7) · chain-construction defects **zero** · **every** repeat-pass worker
verifies the authorization independently · the production mechanism is untouched · the
corrected R2 interpretation (**20 of 35** negated-query failures) remains visible in the
scientific record.

## 6. Boundaries

- **DIAGNOSTIC ONLY.** No modification of the kernel, the trust gate or the refusal
  conditions; no re-run with altered inputs; the counterfactual never enters trusted state.
- **No retroactive repair of R2** and no rewrite of R2's taxonomy or results.
- No ALS or Icarus contribution; no external prover; no LLM.
- No modification of any R1 or R2 artefact, frozen package or preregistration.
- No tuning against the failure set before the analysis is frozen.
- Three repeat executions are part of the protocol, not additional experiments.
- **No label is read anywhere in R3**: the population comes from R2's frozen records and
  archived certificates, which carry no label.

## 7. Carry-forward from R1/R2

| item | treatment |
|---|---|
| **INC-3** (reader/sidecar mismatch) | the fail-closed correction is **preserved**: the reader accepts the digest from the sidecar **or** the executor's authoritative record, and R3's validation exercises a **sidecar-less pass file**, so the gap that caused INC-3 cannot recur |
| **INC-4** (polarity limitation) | **preserved as a permanent record**; R2's taxonomy and results are untouched, and R3 investigates the limitation with a **new, separately frozen** mechanism vocabulary |
| **INC-5** (worker authorization) | **DISCHARGED for R3**: every repeat-pass worker verifies the authorization **independently**; a worker invoked without one refuses and writes nothing |
| INC-2 (metric capture) | preserved: the certificate's actual metric names are recorded |
| recursion coverage | still unresolved; no consulted ProofWriter source contains a recursion family |

## 8. Validation evidence (real execution)

| check | result |
|---|---|
| protocol package byte-reproducible | PASS |
| label separation (AST) | PASS |
| authorization gate | PASS — **15/15 refusal cases**, no output directory |
| population scope (drop / add / manifest-content drift) | PASS |
| **worker enforces authorization (INC-5 discharge)** | PASS — the worker refuses on its own authority and writes nothing |
| **sidecar-less read path (INC-3 carry-forward)** | PASS — a correct read succeeds and a tampered file is refused |
| **polarity discrimination** | PASS — both polarities examined; the two modules agree on candidate counts for every unit |
| counterfactual purity | PASS — the certificate is unchanged by the analysis |
| population groups | PASS — 20 / 15 / 36 |
| **Situation A/B/C separation** | PASS — three constructed situations land on three **distinct** mechanisms, each agreeing with the frozen truth table; the ambiguous predecessor name is absent |
| **Group C requirement preregistered** | PASS — Q7 demands **36 of 36 exact agreement**, and the binding-requirements block repeats it |
| **dates consistent** | PASS — the protocol date is 2026-11-25 and no July date survives in the R3 sources |

R3 test suite: **27/27 passed**. Validation: **13/13 checks**. No tracked experimental implementation file was modified.

**Two preparation-phase defects were found by this validation suite before any execution and
were fixed in preparation**, both in R3's own gate and instrument:

1. **R3's authorization verifier initially delegated to R2's**, which checks R2's field list.
   That would have silently skipped R3's bindings (executor, harness, polarity module, R2
   diagnostics module, unit set, group set, population digest) and crashed instead of
   refusing — the same trap found and fixed in R2. R3 now has **its own** verifier over its
   own full field list.
2. **The mechanism logic classified "only one polarity has candidates" as
   `POLARITY_ASYMMETRY` regardless of which polarity it was.** It now distinguishes
   `POLARITY_ASYMMETRY` (only the **opposite** polarity has rules) from `RULE_SATISFIED`
   (the requested polarity's own rules exist but are unsatisfied), and the counterfactual
   follows the same distinction.

## 9. What this protocol will and will not establish

It will characterise **where completeness actually fails** — candidate discovery, rule
satisfaction, chain construction, or the polarity asymmetry — and it will quantify, as a
diagnostic upper bound, how much a completeness improvement could conceivably recover
**without changing the mechanism**.

It will **not** improve the score, modify the reasoning mechanism, weaken any refusal
condition, re-open R1 or R2, establish unified cognition, neural-substrate contribution,
autonomous learning or general recursive reasoning. **The conservative behaviour R1
demonstrated remains the property to preserve.**

## 10. Artefact hashes

```
9dec3ce62aea00f9cd5c2f31e5eee00adb00645b2393bce7000b45d930a9f8da  prototypes/reasoning/slic_r3_polarity.py
1cd2a65802b71a675581f1a784c02ceaf80d77b4b55be7926bdd6a05eda507bc  prototypes/reasoning/slic_r3_harness.py
0ecfd983cabcc884b0232f5a66d07fb3747f1ac17989f580efa593d7fedf6a51  scripts/slic_r3_generate_protocol.py
519e2ce7c3cf3820053a6c5c468f9fb99e80142405f8264f93dba08bb6073126  scripts/slic_r3_execute.py
eee7b5144b4d89772fb99a8033b072500b2848d7761a53c31728d5369e5df345  scripts/slic_r3_analyze.py
579f28f4fa86e2553cff35b6671d61e58426594e73273802aba50e87f46e95e4  scripts/slic_r3_validate.py
da8c19a98c6b9105a248789e09fee732854c464d9ee6182e502ee2c121d763ad  tests/test_slic_r3.py
```

Any change to these files invalidates a future authorization bound to their digests.

## 11. The open decision

Execution requires an explicit owner authorization naming the digests above. The question is
not only whether to run it, but whether the **mechanism vocabulary** is the right one: R3 can
only classify obstacles that are visible in a certificate, and the vocabulary freezes before
the failures are re-examined.
