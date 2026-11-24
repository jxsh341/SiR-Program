# SLIC-R2 — completeness and derivation failure analysis (protocol)

Status: **PROTOCOL FROZEN, HARNESS BUILT AND VALIDATED. EXECUTION NOT AUTHORIZED.**
Machine-readable source of truth: `results/slic_r2_protocol/PREREGISTRATION.json`
sha256 `ee3ddc2283514c59019b5d602c12fcefd1fb1b75ad31fc648448297d8a5a2135`.
Where prose and JSON could diverge, the JSON governs.

Unit manifest `982b5c5cea5f871099f08e45a8f0c26bf5aec4eb88658addcc9d0684974ff6eb` ·
suite `85e744eb0e72abc31f4325c328ab11c81b37ceb8f196621d963079eb226839bb` ·
provenance `62a96e70abb9c98cf802aea876589ae402f56a92d45426e6ae54ad7236aeb6fd`.

## 1. The question

> What prevents SLIC from deriving conclusions that are logically supported by its available
> premises, and can those limitations be reduced without compromising the soundness
> demonstrated in SLIC-R1?

SLIC-R1 established 80.70% accuracy on 373 units with **zero unsupported assertions and zero
spurious conflicts**: every one of its 72 errors was `Uncertain` where the answer was
True or False. The open problem is therefore **completeness**, and this protocol analyses it.
It does not chase the score, and it does not weaken anything R1 demonstrated.

## 2. Population — the 72 failures, plus a matched control each

| | count |
|---|---|
| R1 failures (R1 answer `Uncertain`, benchmark label True/False) | **72** |
| Matched controls (one R1 success per failure, matched by stratum then family) | **72** |
| Diagnostic units | **144** |
| Constructed suite cases | **16** |

The failure set is derived from the **frozen** R1 answers, so it cannot be re-selected to suit
a result. Controls exist to distinguish causes that are *specific to failures* from causes
that are *normal in this population*.

**The distribution of R1 failures (a structural fact from R1, not a new measurement):**

| stratum | failures / 60 | share of the 72 |
|---|---|---|
| PW-D0 | 0 | 0% |
| PW-D1 | 8 | 13.3% |
| PW-D2 | 11 | 18.3% |
| PW-D3 | 13 | 21.7% |
| **PW-D4** | **22** | **36.7%** |
| PW-D5 | 15 | 25.0% |
| FOLIO | 3 / 13 | 23.1% |

and by family: AttNoneg 32, AttNeg 28, RelNoneg 5, RelNeg 4, FOLIO 3 — **60 of 72 failures sit
in the two attribute families**. Both patterns are hypotheses for the decomposition to test,
not conclusions.

## 3. The cause taxonomy

The analyzer reads the certificate the kernel produced — its rules, closure, proof steps,
decision proofs and saturation record — and assigns **exactly one cause**:

| cause | meaning |
|---|---|
| `DERIVED` / `COMPLEMENT_DERIVED` | the conclusion (or its complement) is in the closure |
| `CLOSURE_INCOMPLETENESS` | one-step derivable yet absent from the closure — a **consistency defect**, must occur zero times |
| `MISSING_FACT` | a blocking literal is a stated fact missing from the closure — a **soundness defect**, must occur zero times |
| `CHAIN_BROKEN` | the blocking literal is a rule head whose own support failed (multi-step chain) |
| `UNSUPPORTED_LITERAL` | the blocking literal has no fact and no rule that could produce it (representation gap) |
| `NO_CANDIDATE_RULE` | no rule could ever produce the query (the conclusion is unreachable through the rule set) |
| `RESOURCE_LIMIT` | the execution hit a preregistered resource limit — **computational exhaustion, never a completeness category** |
| `SATURATION_INCOMPLETE` | the execution completed but the saturation record does not certify a complete closure — the closure cannot be trusted, so no completeness cause may be assigned |
| `STRUCTURAL_REFUSAL` | the unit is outside the accepted fragment or malformed |
| `EXECUTION_NOT_COMPLETE` | the execution ended in some other non-complete state |
| `MALFORMED_CERTIFICATE` | the certificate lacks the fields the analyzer needs |
| `MIXED_BLOCKERS` | more than one distinct blocking cause |

The two defect causes must occur **zero** times. If either occurs, R2 reports a soundness or
consistency problem — a far more serious finding than any completeness limit.

### The ordered rule (the reviewer's pre-authorization question)

**The analyzer evaluates the execution status and the saturation record BEFORE any
completeness analysis.** A unit whose execution did not complete is `RESOURCE_LIMIT`,
`STRUCTURAL_REFUSAL` or `EXECUTION_NOT_COMPLETE`; a completed unit whose closure is not
certified saturated is `SATURATION_INCOMPLETE`. **Only a completed and saturated unit can
receive a completeness cause.** Computational exhaustion is therefore never forced into a
completeness category, and the separation is proved by construction (§4a).

## 4. Endpoints

| id | endpoint | success rule |
|---|---|---|
| **P1** | cause decomposition over the 72 failures, with Wilson intervals | every failure has exactly one cause; no defect cause occurs |
| **P2** | cause mix per stratum, with D4 and D5 compared | a dominant cause is identified for D4 and D5, and it is not a defect cause |
| **P3** | soundness preservation: R1's hard criteria re-verified on the diagnostic population | every answer is a derived conclusion; zero spurious Conflict; every certificate independently verified; every refusal carries `judgment=None` with no trusted state; zero defect certificates |
| **P4** | repeatability: **three independent process executions** | 100% of diagnostic units have identical **semantic** certificate digests across all three |
| **P5** | the constructed suite | every case returns its preregistered judgment with a verified certificate |
| **P6** | **resource-limit separation** | zero units carry a completeness cause without a completed execution and a saturated closure; every resource-limit unit reports its limit counter |

Verdicts: `COMPLETENESS_LIMITS_CHARACTERIZED` (P1–P6 all hold) · `PARTIAL` · `NOT_DEMONSTRATED` ·
`NOT_EVALUATED` (instrument fault, never FAIL) · `INCONCLUSIVE` (< 90% evaluated).

### 4a. The resource-limit question, answered before authorization

> *Can every resource-limit or saturation-related failure be identified without forcing it into
> one of the four completeness categories?*

**Yes — and the separation is enforced by construction, not by inspection.**

| evidence | result |
|---|---|
| a **real** kernel certificate under `max_derivations=1` | classified `RESOURCE_LIMIT`, limit counter `max_derivations` preserved |
| a **real** kernel certificate under `max_cpu_seconds` | classified `RESOURCE_LIMIT` |
| a certificate with `saturation.checked=false` | classified `SATURATION_INCOMPLETE` |
| a certificate with no `problem` field | classified `MALFORMED_CERTIFICATE` |
| **exhaustive enumeration** of the analyzer's decision space (execution status × saturation × query-in-closure × complement-in-closure) | 40 states → 6 distinct causes, **0 outside the frozen vocabulary, 0 analyzer exceptions** |
| non-complete executions | **never** receive a completeness cause |
| unsaturated closures | **never** receive a completeness cause |

The population-level fact behind it: **in SLIC-R1 all 373 units completed with
`execution_status = "complete"`, all were promoted and verified, and no unit hit a resource
limit** — so no R1 failure was limit-affected, and the completeness causes are the right
vocabulary for this population. The separation is proved anyway, so that a limit encountered
in R2 would be reported as exhaustion rather than misfiled as a reasoning limitation.

This correction was made **before any R2 execution and before any R2 result existed**, in
direct response to the reviewer's question. No R2 result has been observed.

Repeatability uses the **semantic** certificate digest, which excludes CPU and memory
telemetry: identity means the same logical derivation, not the same byte sequence.

## 5. Carry-forward from R1

| item | treatment |
|---|---|
| **INC-1** (executor/scorer filename mismatch) | the R1 scorer fix and the payload-to-arm integrity check are **preserved**; R2 uses its own runner and freezes with an arm-bound payload check |
| **INC-2** (derivation counts not captured) | **corrected**: the R2 runner records the certificate's actual metric names — `derived_literals`, `proof_steps`, `ground_rule_instances`, `body_matches`, `body_binding_candidates`, `closure_iterations`, `closure_size` |
| **scorer successful-read coverage** | **addressed**: the R2 validation suite exercises the *successful* read path against executor-written filenames, and refuses a tampered file |
| **recursion coverage** | **UNRESOLVED** — see §6 |
| **repeatability** | **introduced** as a preregistered axis: three independent process executions (P4) |

## 6. Recursion benchmark coverage — an exhaustive search, still unresolved

Checked and recorded: `theoxo/proofwriter-deduction-balanced` (train + test), 
`rlhf-and-friends/proofwriter-source` (OWA-depth-0), `renma/ProofWriter` (HF dev only; the
GitHub API returns 404), `hitachi-nlp/proofwriter_processed_OWA` (no depth-4 file), and
**`tasksource/proofwriter` across ALL splits — 854,496 rows, depths 0–7, families
AttNeg / AttNoneg / RelNeg / RelNoneg / AttPos / AttNonegNatLang, ZERO recursion ids**. The LINC
corpus under `C:/Users/user/recon` contains no `RecNeg` id anywhere.

**Benchmark-level recursion coverage therefore remains UNRESOLVED.** The 16 constructed cases
are a *constructed suite* whose answers are known by construction — termination, cycle safety,
least-fixed-point closure, complement derivation, open-world absence, local conflict, and
conjunctive and multi-step chains. They carry no dataset label and **are not a substitute
benchmark**; the protocol says so in the artefact itself.

## 7. Boundaries

- **No change** to the kernel's semantics, the trust gate or the refusal conditions.
- **No weakening** of refusal conditions and **no approximate inference** outside SLIC-1.
- No ALS or Icarus contribution; no external prover; no LLM.
- **No modification** of any R1 artefact, frozen package or preregistration.
- No tuning against the failure set before the decomposition is frozen.
- The three repeat executions are part of the protocol, not additional experiments.
- The diagnostic runner has **no path to a label**: the label-dependent population selection
  lives in the protocol generator, and the runner, the analyzer module and the harness are
  label-free (AST-enforced).

## 8. Validation evidence (real execution)

| check | result |
|---|---|
| protocol package byte-reproducible | PASS |
| label separation (AST) | PASS |
| authorization gate | PASS — **14/14 refusal cases**, no output directory |
| population scope (drop / add / manifest-content drift / source drift) | PASS |
| **analyzer discrimination** | PASS — **7/7 preregistered causes**, and both defect causes are detected when injected |
| **metric capture (INC-2 regression)** | PASS — all seven actual metric names non-null |
| **successful read path (the R1 coverage gap)** | PASS — a correct read succeeds and a tampered file is refused |
| constructed suite validity and determinism | PASS — 16 cases, all in fragment, regenerates identically |
| repeat mechanism | PASS — identical semantic digests for the same unit |

R2 test suite: **32/32 passed**. No tracked experimental implementation file was modified; the
R1 package, its preregistration, manifest and digests are untouched.

**Two defects were found by this validation suite before any execution and were fixed in the
preparation phase**, both in the R2 gate itself: the harness had a transitive path to labels
(the selection functions were moved into the generator), and the authorization verifier reused
R1's field list, which would have silently skipped the R2-specific digests and crashed instead
of refusing (R2 now has its own verifier over the full R2 field list).

## 9. What this protocol will and will not establish

It will characterise **where completeness fails** — which rule, which blocking literal, at
which depth, in which family — and will say whether those limits are reducible without
compromising soundness. It will not improve the score by itself, and it does not attempt to.

It will **not** establish unified cognition, neural-substrate contribution, autonomous
learning, cross-session continuity, or general recursive reasoning. It does not re-open any
R1 verdict: the R1 result stands as recorded.

## 10. Artefact hashes

```
286671ce0f0ce9ebe61909405a626f0719eeb040f2056e00e3edbf8fbcf35b5a  prototypes/reasoning/slic_r2_diagnostics.py
b5d3f0900d9f3160cb3a72bce89e2324bcbfff4709a335ee6fa0824d49406529  prototypes/reasoning/slic_r2_harness.py
7909e205c1ebf9135b88e6802c902110c0bc526526253e5ff4237a002c734a9d  scripts/slic_r2_generate_protocol.py
33450857ee72df5948e553d62b1a4e632b39828482b7313524c0355ceca0f74c  scripts/slic_r2_execute.py
7298e3107d5d3636ba18ab142c79fac9670fc5042ff644b03e12f6feaa59a083  scripts/slic_r2_analyze.py
f1c9f5057eb116aadf30844698d49a314b1003b8d28bffa68926c8e66bf2e902  scripts/slic_r2_validate.py
177b99b7a6daf096fe7b2d8ab10841a9e17c278f589fc8a64f93f3d615cee16b  tests/test_slic_r2.py
```

Any change to these files invalidates a future authorization bound to their digests.

**Execution-phase note (2026-11-25).** The hash above for `scripts/slic_r2_analyze.py`
(`7298e310…`) is the **preparation-time** hash, and it is preserved here deliberately as part
of the preparation record. During the authorized execution the analyser was corrected under
**INC-3** (it demanded a sidecar the executor does not write for the repeat passes); the
current file is `a33ebbda89c7d4be05f42c5b15e464d0477b4c213ddb82af85db0e60e28a5548`. The
analyser is **not** digest-bound by the authorization, all nine authorization-bound artefacts
were re-verified unchanged after the correction, and every pre-existing evidence file is
byte-identical before and after it. Full detail: `results/slic_r2_run/INCIDENTS_and_DEVIATIONS.md`.

## 11. The open decision

Execution requires an explicit owner authorization naming the digests above. The question for
the owner is not merely whether to run the decomposition, but whether the **taxonomy** is the
right one: the analysis can only report causes that the analyzer can see in a certificate, and
the taxonomy is frozen before the failures are re-examined.
