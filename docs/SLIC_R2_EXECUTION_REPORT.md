# SLIC-R2 — completeness and derivation failure analysis (execution report)

Status: **EXECUTION COMPLETED. VERDICT: COMPLETENESS_LIMITS_CHARACTERIZED** (all six
preregistered endpoints pass), with one **declared limitation of the frozen taxonomy**
(§7, INC-4) and three recorded incidents/deviations (§8).

This report analyses R1's 72 failures. It does **not** replace or rewrite R1, and it does not
propose an architectural change.

| item | value |
|---|---|
| authorization | `authorization/slic_r2_execution_authorization_2026-11-25.json`, owner grant, `experiment_execution_authorized: true` |
| preregistration | `ee3ddc2283514c59…` (unchanged) · manifest `982b5c5cea5f8710…` · suite `85e744eb…` |
| executor / harness / diagnostics | `33450857…` / `3389805b…` / `ae62e974…` (all unchanged) |
| diagnostic units executed | **144** = 72 R1 failures + 72 matched controls |
| constructed suite cases | **16** |
| independent process executions | **3** (plus the suite and null arms) |
| certificates archived | **160** (all raw certificate bodies preserved) |
| executions | one authorized execution; the three passes are preregistered repeatability |
| labels | used only to select the study population and to report the diagnostic answers; the kernel and analyser never saw a label |
| substrate / external prover / LLM | none |

## 1. P1 — cause decomposition of the 72 failures

Every failure carries exactly one cause. **No unit is unclassified and neither defect cause
occurred** (`CLOSURE_INCOMPLETENESS`, `MISSING_FACT`): zero consistency defects and zero
soundness defects.

| cause | n | share | Wilson 95% |
|---|---|---|---|
| `NO_CANDIDATE_RULE` | 57 | **79.2%** | [0.684, 0.869] |
| `UNSUPPORTED_LITERAL` | 9 | 12.5% | [0.067, 0.221] |
| `CHAIN_BROKEN` | 5 | 6.9% | [0.030, 0.152] |
| `MIXED_BLOCKERS` | 1 | 1.4% | [0.002, 0.075] |

**The controls decompose perfectly**: 35 `DERIVED` + 37 `COMPLEMENT_DERIVED` = 72. The
analyser separates units whose conclusion was derived from units whose conclusion was not,
with no overlap — a positive-control check on the instrument itself.

**Read §7 before interpreting the dominant cause.** For 35 of the 72 failures the conclusion
is a *negated* literal, and the frozen analyser characterises the query literal's derivation
only; for **20** of those, the complement's rule chain exists and is unsatisfied but was not
examined. The 79.2% figure is therefore **not** a claim that 79.2% of the conclusions are
unreachable. (See the correction note in §7: an earlier version said 25 here.)

## 2. P2 — per-stratum cause mix, and the D4/D5 question

| stratum | failures | dominant cause | share | defect? | full mix |
|---|---|---|---|---|---|
| FOLIO | 3 | `NO_CANDIDATE_RULE` | 100% | no | 3 |
| PW-D1 | 8 | `NO_CANDIDATE_RULE` | 100% | no | 8 |
| PW-D2 | 11 | `NO_CANDIDATE_RULE` | 91% | no | 10, 1 `UNSUPPORTED_LITERAL` |
| PW-D3 | 13 | `NO_CANDIDATE_RULE` | 85% | no | 11, 1 `UNSUPPORTED_LITERAL`, 1 `CHAIN_BROKEN` |
| **PW-D4** | **22** | `NO_CANDIDATE_RULE` | **64%** | no | 14, 5 `UNSUPPORTED_LITERAL`, 3 `CHAIN_BROKEN` |
| PW-D5 | 15 | `NO_CANDIDATE_RULE` | 73% | no | 11, 2 `UNSUPPORTED_LITERAL`, 1 `CHAIN_BROKEN`, 1 `MIXED_BLOCKERS` |

**No stratum has a defect cause as its dominant cause**, as P2 required.

**On the D4 hypothesis — an observation, not a conclusion.** D4 is the weakest stratum, but
the preregistered analysis does **not** show a distinct D4 mechanism: the dominant cause is
the same as in every other stratum. What *does* differ is the **heterogeneity** — D4's mix is
the most spread (64% / 19% / 14%) against D1's and FOLIO's single-cause profile, and D4
contains 3 of the 5 `CHAIN_BROKEN` units. The composition of D4's reasoning tasks therefore
remains an **open question**, and the preregistered analysis cannot distinguish "D4 has a
distinct mechanism" from "D4 mixes several mechanisms".

## 3. P3 — soundness preservation (R1's hard criteria, re-verified)

| check | result |
|---|---|
| units promoted | 144/144 |
| certificates independently verified | **144/144** |
| unsupported assertions | **0** |
| spurious Conflict judgments | **0** |
| refusals carrying a judgment | **0** |
| non-promoted units with trusted state | **0** |
| certificate soundness violations | **0** |

Every R1 soundness property held on the diagnostic population. Nothing was traded away.

## 4. P4 — repeatability: three independent process executions

**144/144 units have identical semantic certificate digests across all three executions
(agreement rate 1.000).** The semantic digest excludes CPU and memory telemetry, so identity
here means the same logical derivation, not the same byte sequence. An independent archive
re-derived all 144 certificates from the frozen package and reproduced **144/144** semantic
digests and **144/144** cause assignments.

## 5. P5 — constructed suite: 16/16 PASS

Every constructed case returned its preregistered judgment with an independently verified
certificate: transitive chains of length 2–6 (True), transitive closure over a cycle (True,
terminating), mutual recursion with and without a base case (True / Uncertain), complement
derivation (False), explicit negation both ways (Conflict), open-world absence (Uncertain,
never False), a self-loop (Uncertain, terminating), and the conjunctive and multi-step chain
cases.

## 6. P6 — resource-limit separation

**PASS.** Zero units carried a completeness cause without a completed and saturated
execution; zero resource-limit units lacked a limit counter; and in fact **zero
resource-limit events occurred** across all 160 archived certificates, and **zero malformed
certificates** occurred. The separation the reviewer required before authorization held in
practice as well as in construction.

## 7. Declared limitation — the frozen taxonomy does not characterise a negated conclusion's complement

**35 of the 72 failures have a negated query literal.** For all 35 the frozen analyser
reported `NO_CANDIDATE_RULE`, because it reasons about rules whose head matches the query
literal *including polarity*. For **20 of those 35**, the **complement** has candidate rules
whose bodies are unsatisfied — a different mechanism, and one the frozen analyser did not
examine. For the remaining **15**, the complement has no candidate rules either, so the
`NO_CANDIDATE_RULE` reading stands for both polarities.

> **CORRECTION (2026-07-25, after the R2 execution).** An earlier version of this report and
> of `results/slic_r2_run/INCIDENTS_and_DEVIATIONS.md` stated "for **25** of those 35". That
> figure conflated two denominators: **25** is the number of the **57** `NO_CANDIDATE_RULE`
> failures that have complement candidates — comprising **20 negated-query** units and **5
> positive-query** units whose complement is a negated literal and whose theory contains a
> negated-head rule. The correct figure for the **35 negated-query** failures is **20**. The
> measurement was recomputed independently by two methods (the R2 diagnostics module and the
> R3 polarity module) and they agree on every unit, so no stored result changed: the cause
> counts, the stratum mixes, all six endpoint verdicts, the 144/144 repeatability result and
> the 144/144 archive re-derivation are unaffected. **Only this interpretive number was
> wrong.** The reviewer's note inherited the same figure from this report.

The instrument is not broken: of the **36 negated-query controls**, **34** were correctly
classified `COMPLEMENT_DERIVED` and 2 `DERIVED`. The limitation bites only in the failure case.

This was **not repaired**, because repairing it would be precisely the post-hoc taxonomy
change the owner and the reviewer forbade. It is reported with quantified evidence and is the
first item for the next protocol version's taxonomy refinement.

## 8. Incidents and deviations (full detail in `results/slic_r2_run/INCIDENTS_and_DEVIATIONS.md`)

- **INC-3 (analysis phase).** The analyser required a sidecar for every frozen file; the
  executor records the three repeat-pass digests in `execution_log.json` instead. The analyser
  refused fail-closed before joining any label. The fix is in the **unbound reader**; all nine
  authorization-bound digests were re-verified unchanged, and all nine pre-existing evidence
  files are **byte-identical** before and after.
- **INC-4 (declared limitation).** §7 above.
- **INC-5 (design weakness in the authorized package).** The internal repeat-pass worker does
  not itself check the authorization. The parent gate ran first and passed; post-execution
  verification reproduced 144/144 semantic digests, so no pass file was tampered with. Reported,
  not repaired — repairing it would change the executor's digest and invalidate the grant.
- **0 resource-limit events, 0 malformed certificates, 0 certificate soundness violations, 0
  cause disagreements, 0 inconclusive units.** The null arm scored 0.000, as expected for a
  population deliberately enriched in failures.

## 9. The reviewer's two hypotheses, as questions

**Hypothesis A — D4 concentration.** D4 carries 22 of 72 failures (36.7%) against D5's 15.
*Not established.* The dominant cause is identical across strata; D4's mix is merely the most
heterogeneous. Whether D4's weakness is a distinct mechanism or a compositional artefact of
its task mix remains **open**.

**Hypothesis B — attribute-family concentration.** 60 of 72 failures sit in AttNeg (28) and
AttNoneg (32). *Partially supported, with a caveat.* The cause mix does differ by family:
AttNeg is 93% `NO_CANDIDATE_RULE`, AttNoneg 72%, RelNoneg 40% with **all five** `CHAIN_BROKEN`
units and the single `MIXED_BLOCKERS` unit, RelNeg 75%. Relation families therefore fail
differently — through broken chains — while attribute families overwhelmingly fail as "no
candidate rule". But **RelNoneg has only 5 failures**, so its interval is very wide, and the
negated-query limitation (§7) applies unevenly across families (negated queries are 54% of
AttNeg and AttNoneg failures but only 20% of RelNoneg's). **This is a question for R2.1, not
an architectural conclusion.**

## 10. Actual derivation metrics (INC-2 corrected)

| stratum | derived literals (median) | proof steps | ground rule instances | closure iterations | kernel CPU |
|---|---|---|---|---|---|
| FOLIO | 2 | 2 | 15 | 2 | 0.0156 s |
| PW-D0 | 3 | 3 | 16 | 2 | 0.0156 s |
| PW-D1 | 5 | 5 | 25 | 4 | 0.0156 s |
| PW-D2 | 6 | 6 | 27 | 4 | 0.0156 s |
| PW-D3 | 6 | 6 | 26 | 4 | 0.0156 s |
| PW-D4 | 6 | 6 | 29 | 5 | 0.0156 s |
| PW-D5 | 7 | 7 | 30 | 6 | 0.0156 s |

Depth shows up in derivations (3 → 7), grounding (16 → 30) and closure iterations (2 → 6),
while CPU stays flat at the timer's resolution. The cost axis is measurable again, which
INC-2 had prevented.

## 11. Where this leaves the programme

| milestone | scientific question | status |
|---|---|---|
| SLIC-R1 | can SLIC demonstrate reliable reasoning? | **DEMONSTRATED** (80.70%, zero unsupported assertions) |
| **SLIC-R2** | **why does SLIC fail to derive supported conclusions?** | **COMPLETENESS_LIMITS_CHARACTERIZED** (72 failures decomposed, no defect cause, soundness fully preserved) |
| SLIC-R3 | can the identified limitations be reduced without sacrificing soundness? | future |

R1 stands as a completed experimental result. R2 explains its failures and preserves every
soundness property R1 demonstrated. It establishes **no** architectural conclusion, **no**
unified cognition, **no** neural-substrate contribution, **no** general recursive reasoning,
and it does not improve the accuracy score. The next version's first task is a taxonomy that
also characterises the complement of a negated conclusion.

## 12. Evidence artefacts

```
results/slic_r2_run/diagnostics_pass1.json          144 diagnostic answers, frozen (pass 1)
results/slic_r2_run/diagnostics_pass2.json          pass 2
results/slic_r2_run/diagnostics_pass3.json          pass 3
results/slic_r2_run/suite_frozen.json  + .sha256   16 constructed cases, frozen
results/slic_r2_run/null_frozen.json    + .sha256   144 null-arm answers, frozen
results/slic_r2_run/execution_log.json              bindings, limits, digests, cause counts
results/slic_r2_run/repeatability.json              3-pass agreement
results/slic_r2_run/analysis.json                   P1-P6 analysis
results/slic_r2_run/certificate_archive.json        archive manifest: 144/144 digest + cause re-verification
results/slic_r2_run/certificates/                   160 raw certificate bodies
results/slic_r2_run/INCIDENTS_and_DEVIATIONS.md     INC-3, INC-4, INC-5
results/slic_r2_run/.pre_analyzer_fix_hashes.json   evidence hashes before the reader fix
```
