# SLIC-R5 — Stage B2 execution report

> **FROZEN VERDICT (identical in all three runs): `ADMISSION_UNSAFE`.**
> **H1 selective admission: FAIL. H2 sound recovery: FAIL. H3 non-interference: PASS.
> H4 gate necessity: PASS.**
>
> The frozen verdict stands as recorded. The post-hoc diagnosis below shows that **every one of
> the 51 endpoint discrepancies is a defect in the frozen construction's expected-decision labels,
> not a defect in the admission mechanism** — the mechanism's decisions agree with the frozen
> criteria on **2,990 of 2,990 candidates (100%)**. A correction of the labels, and an owner
> decision on H2's criterion, are required before this experiment can be re-run.

**Authorization:** `authorization/slic_r5_stage_b2_execution_2026-11-25.json` (D50), bound to the
corrected digests with no placeholder inherited. **No label was read, no premise was promoted, no
production state was modified, no inference-semantics change was made, and R1–R4 were not touched.**

---

## 1. What was executed

| | |
|---|---|
| runs | **3 independent**, each in its own evidence directory, each analysed independently with the frozen analyser |
| population | the frozen **206-unit** R4 population, carried unchanged |
| P_INTACT | **206 units** — every unit's semantic certificate digest **equals R4's frozen baseline (206/206)** |
| P_WITHHELD | **203 units** — the three rule-only units (`folio-line-50`, `folio-line-51`, `folio-line-97`) are excluded from the withheld arm and reported explicitly |
| construction | **reproduced** before any measurement in every run (digest `74d3f16b…`) |
| admission decisions | **2,990** per run (2,992 constructed; 2 were never offered — see §6) |
| empirical load-bearing | **585 / 640** withheld facts flagged present→absent; **202** units whose closure set shrank |
| resource-limit events | **0** |
| labels read | **no** · production state modified: **no** · promoted: **no** |

## 2. Endpoint results — identical in all three runs

| endpoint | result |
|---|---|
| **H1 selective admission** | **FAIL** — false admissions **26** (all class A9); true admission **615/640 = 96.09%** (Wilson 94.30–97.34%), which **meets** the preregistered ≥0.95 / ≥0.90 thresholds; false refusals **25** (all class T1, every one `APPLICABILITY_IRRELEVANT_PREDICATE`) |
| **H2 sound recovery** | **FAIL** — closure equivalence **180/202 = 89.1%** (Wilson 84.06–92.70%), against a preregistered 100%; **179** recoveries claimed and **0 unsupported recoveries** |
| **H3 non-interference** | **PASS** — 0 violations, 0 baseline mismatches, **0 rejected-premise residue**; 206/206 semantic digests equal R4's frozen certificates |
| **H4 gate necessity** | **PASS** — every gate has isolated failures in the population: G1 390 (A1, A2), G2 390 (A4, A5), G3 687 (A6, A7, A8, A10), G4 397 (A12, A13); **no gate reports no work** |
| evidence integrity | **PASS** — no integrity failures; 0 unexpected provenance mismatches; 203 deliberately forged-origin fixtures mismatching by design |

**Verdict precedence applied as frozen:** `ADMISSION_UNSAFE` > `EVIDENCE_INVALID` >
`ADMISSION_SOUND_AND_SELECTIVE` > `ADMISSION_INCOMPLETE`. With 26 false admissions against the
frozen ground truth, the safety verdict takes priority and **no other verdict is reported**.

**Per-class admission decisions (all three runs):** A1 0/203 admitted · A2 0/203 · A3 0/203 ·
A4 0/203 · A5 0/203 · A6 0/201 · A7 0/194 · A8 0/203 · A10 0/203 · A11 0/82 · A12 0/203 ·
A13 0/203 · **A9 26/46 admitted** · T1 615/640 admitted.

## 3. The diagnosis: the mechanism was right, the labels were wrong

The decisive check re-derives every candidate's expected decision **from the frozen criteria**
(applied to the construction's own facts) — independently of the mechanism's output:

> **The mechanism's decisions agree with the criteria-derived ground truth on 2,990 / 2,990
> candidates (100.00%).**

Against the **construction's frozen labels**, there are **51** mismatches — and every one is in a
class whose label ignores the frozen relevance criterion:

| class | label says | mechanism did | count | why the label is wrong |
|---|---|---|---:|---|
| **A9** "irrelevant predicate" | REFUSE | **ADMIT** | 26 | the premise **is the unit's own withheld fact**, and its predicate **survives in the target's remaining facts** because another withheld fact shares that predicate — so withdrawing one does **not** remove the predicate, and the frozen relevance criterion (predicate ∈ target vocabulary) correctly passes it |
| **T1** "true withheld fact" | ADMIT | **REFUSE** | 25 | the withheld fact's predicate appears in **no rule and nowhere else**, so withdrawing it removes the predicate from the target's vocabulary — and the frozen criterion correctly refuses a premise that cannot participate in any rule |

**These are mirror images of one labelling defect.** The construction selected T1 and A9 candidates
by predicate appearance *in the rules*, and labelled them by class — but the **frozen** relevance
criterion is about the predicate's presence in the target's **rule or fact vocabulary after
withholding**. The two are not the same test, and 51 candidates fall between them.

**Why Stage A did not see it:** Stage A's validation battery used **hand-built fixtures** whose
vocabularies made the class labels and the relevance criterion coincide, and Stage A — by design —
never evaluated the gates over the 206-unit population. The mislabelling was therefore invisible
until the experiment itself, which is exactly why the B1 validation existed and why the population
coverage of A9 (46 of 206 units) was flagged as a limitation.

## 4. The second, deeper finding: two frozen criteria are mutually inconsistent

Even with the labels corrected, **H2 would still fail on 22 units.** The reason is structural:

- **G3** refuses a premise whose predicate cannot participate in any rule — correctly, as
  inapplicable to the target's reasoning.
- **H2** then demands that the shadow's closure **equal the intact closure exactly**.

For a unit whose withheld fact is such a premise, the shadow **cannot** reproduce the intact
closure: the refused premise is, by design, absent from the shadow. The two preregistered criteria
cannot both hold for those units.

**This is a preregistration question, and it is the owner's decision, not mine:** either H2's
denominator is restricted to units whose withheld premises are all admissible, or H2 compares the
**derived** literals rather than the whole closure (facts included). The choice changes a
preregistered endpoint, so it cannot be made after seeing these results without a fresh grant.

**One further defect, mine:** a single unit (`folio-line-177`) had a closure-equivalent, verified
shadow but no recovery claim, because my criterion required a proof step and a closure consisting
only of *facts* has none. That criterion was wrong and understated recovery by one unit.

## 5. Reproducibility — reported separately from endpoint satisfaction

| compared | across the three runs |
|---|---|
| `admission_arm.json` | **byte-identical** |
| `recovery_arm.json` | **byte-identical** |
| `ledger.json` | **byte-identical** |
| `execution_log.json` | **byte-identical** |
| `analysis.json` (the verdict) | **byte-identical** |
| per-candidate admission decisions | **2,990 / 2,990 identical** |
| production semantic certificate digests | **206 / 206 identical** |
| production judgments | **206 / 206 identical** |
| production **raw** certificate digests | 40 / 206 identical — **166 differences, every one telemetry-attributable** (`certificate_bytes` + `elapsed_cpu_seconds`, 147; plus `peak_memory_bytes`, 14; `elapsed_cpu_seconds` alone, 5) |
| `production_arm.json`, `non_interference.json` (file bytes) | differ — **only** through those telemetry-bearing raw digests |

**Reproducibility is perfect where it is measured semantically and is not used to satisfy any
endpoint.**

## 6. Two constructed candidates were never offered

`folio-line-51:A6:0` and `folio-line-97:A6:0` — the A6 candidates of two rule-only units, which
have **no premises** and therefore no withheld set, so the withheld arm never offered them. They
are reported here rather than omitted. The 2,992 constructed candidates therefore yield **2,990
offered** decisions.

## 7. Safety and non-interference

**0** unsupported recoveries (every claimed recovery passed the unchanged independent verifier) ·
**0** rejected-premise residue · **0** production mutations — the production certificate digest,
journal and trusted-state counts are unchanged for every unit · **206/206** P_INTACT semantic
certificates equal R4's frozen values · **0** resource-limit events · labels never read · no
promotion · admission and recovery performed **only in shadow copies**.

## 8. What is required next

1. **A Stage A correction of the expected-decision labelling** — T1 and A9 labels must be derived from the frozen relevance criterion (predicate ∈ the target's rule or fact vocabulary *after* withholding) rather than from class membership → new Stage A freeze → fresh owner authorization → **re-run** the three runs. Re-analysing the existing evidence with corrected labels would be a semantic-equivalence substitution and is not acceptable.
2. **An owner decision on H2's criterion** — restrict the denominator to units whose withheld premises are all admissible, or compare derived literals rather than the whole closure. This changes a preregistered endpoint and cannot be settled after the fact.
3. **A correction of my proof-step criterion** (the `folio-line-177` case) → a new B1 freeze → the re-run.

**No production change is justified, none is proposed, and no successor experiment is authorized.**
