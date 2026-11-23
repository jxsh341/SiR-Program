# R2 PREREGISTRATION — can the existing SiR loop perform shallow formal reasoning?

**Status: PREREGISTERED, NOT EXECUTED.** Written 2026-11-23. No R2 unit has been run and no
result exists. This document fixes the population, the inference path, the baselines, the
measurements, the failure attribution and the interpretation rules **before** any answer is
produced. Execution requires a separate owner authorization naming this document's digest,
in the same form as the V6 D8 authorization.

R1 is complete and accepted (`docs/R1_SYMBOLIC_ENCODER.md`). R2 is not an extension of R1
and not a review of it.

## 1. The question

Can SiR's **existing cognitive loop**, with no external reasoning engine, produce correct
True / False / Uncertain judgments on shallow first-order deduction problems?

This is a **feasibility** question, asked before any question of score. It is motivated by a
finding made while preparing this protocol, and that finding is part of the protocol rather
than an embarrassment to be worked around.

## 2. The finding that shapes the design: there is no general inference interface

On 2026-11-23 the SiR production packages were inventoried (`src/m1`: 44 modules;
`src/integration`, `src/strategies`) and searched for a general inference mechanism —
forward or backward chaining, unification, resolution, rule-based deduction, or any
interface that accepts logical premises.

**No such mechanism exists.** What the architecture reports call "Reasoning" is
**multi-cue XOR binding** in a task domain (Stage 7/8: 0.7167 average against 0.50 chance;
delay variants at chance), not deduction over premises. The only component in the repository
that parses logical syntax is the R1 encoder, which by construction performs no inference.

Consequences that this protocol accepts rather than disguises:

- There is **no existing entry point** that takes a set of first-order premises and returns
  an entailment judgment. R2 therefore measures **whether the existing loop can express and
  answer these problems at all**, before it measures how well it answers them.
- An answer produced by anything other than the loop's own dynamics would be an artefact of
  the presentation layer. The adapter is therefore constrained to be **inference-free**, and
  a control exists to prove it (§5).
- A result of **"feasibility not demonstrated"** is a real, informative and fully acceptable
  outcome of this protocol. It would tell us that SiR needs a reasoning mechanism it does
  not currently have, which is exactly what a feasibility-first criterion is for.

## 3. Population

| item | value |
|---|---|
| depth 0 | the **60** samples of `recon/data/proofwriter_depth0.jsonl`, 20 True / 20 False / 20 Uncertain |
| depth 1 | the **60** samples of `recon/data/proofwriter_depth1.jsonl`, same label balance |
| source | `recon/data/proofwriter_eval_360.jsonl`, sha256 `a1a43e17742ebeb2b3f3bd17f4b51f21cc1dcd57649e99449da95b75e307a30e` |
| encoded form | `recon/encoded/proofwriter_encoded.jsonl`, sha256 `734ab2cef6272a23b88db7c0b713d812eaf838acd9de6d9ef98aa63b080e63b7` |
| encoding coverage | **60/60 at depth 0 and 60/60 at depth 1** — there are **no encoding exclusions** in this population |
| total | **120 units** |

Sample identities are preserved end to end: every unit record carries the dataset's own `id`
(e.g. `RelNeg-OWA-D5-318`), its depth, and the sha256 of its encoded form.

## 4. The inference path

```
R1 encoder  →  presentation adapter (INFERENCE-FREE)  →  existing SiR loop  →  ternary answer
```

### 4.1 What the encoder supplies

For each unit: the encoded premises and the encoded conclusion, in the R1 representation,
with their canonical forms and digests. The encoder's output is fixed before execution and
is not regenerated during it.

### 4.2 What the presentation adapter MAY do

- Map predicate symbols and constants to SiR-native symbols by a **fixed, bijective,
  preregistered table** (the table is frozen with the execution, and its digest recorded).
- Present the premises to the loop in the loop's native input format, and read the loop's
  native output.
- Map the loop's native output to True / False / Uncertain by a **fixed rule** with three
  designated output symbols. Any other output is an **invalid output**, counted as such and
  never coerced into an answer.

### 4.3 What the presentation adapter MAY NOT do

It may not perform, implement or approximate any of the following, in code or in effect:

- modus ponens, modus tollens, unification, substitution for inference, or proof search;
- forward or backward chaining, truth-table evaluation, constraint propagation, or any
  evaluation of the encoded formulas' truth or satisfiability;
- any use of the sample's label, proof depth, or the distribution of labels in the
  population, at any point before the answer is frozen;
- any call to Prover9, another theorem prover, a language model, or an external reasoning
  service;
- any selection among candidate answers based on the premises (that would BE the reasoning).

**The adapter is a translator of representations, never a source of answers.** If a
presentation cannot be constructed without violating these rules, the unit is recorded as an
**adapter failure**, not as a SiR failure and not as an answer.

### 4.4 The loop under test

The existing production loop and its native read-out, as used by the M1 work
(`src/m1` coordinator / working memory / read-back pathway), with **no modification** to
its architecture, weights, plasticity, or task definitions. If no native input format can
express a unit within the rules of §4.3, that unit is an expressiveness failure (§7), which
is a measurement of the loop's present limits and not a defect to be repaired mid-run.

## 5. Controls that keep the attribution honest

1. **Null-loop control.** The same adapter with SiR's processing replaced by a pass-through
   must yield the designated Uncertain/invalid output on **every** unit. If the null control
   scores above chance, the adapter is supplying answers and the run is invalid. Executed on
   the full 120-unit population before the SiR result is read.
2. **Adapter self-test.** A static check that the adapter's source contains none of the
   operations in §4.3, plus a behavioural check that with a null loop its output does not
   depend on the premises' content (only on their presentation).
3. **Label sequestration.** Labels live in a separate evaluation file that the inference
   process never opens. The inference process receives only `id`, `premises` and
   `conclusion`. Labels are joined **after** all 120 answers are frozen. A harness check
   proves the label file was not opened during inference, and the R1 blindness property
   (identical encodings under label permutation) is re-asserted at execution time.
4. **Frozen protocol.** No change to the population, the adapter's symbol table, the
   baselines, the measurements or the interpretation rules after the first answer is
   produced. Any change requires a new preregistration and a new result directory.

## 6. Baselines

Computed separately for depth 0 and depth 1, on the same 60 samples per depth:

- **Chance**: 1/3 ≈ 0.3333 (three labels, balanced by construction).
- **Majority**: the accuracy of always predicting the most frequent label **within that
  depth's population**. With the balanced design this is also 1/3, and it is computed from
  the labels rather than assumed, so any imbalance would be visible instead of hidden.
- **Literature context only**: LINC's published ProofWriter numbers (GPT-3.5, GPT-4,
  StarCoder+; CoT and neurosymbolic), quoted as literature with their own conditions. They
  are not re-run and are not SiR baselines.

## 7. Primary measurements

Reported for depth 0 and depth 1 separately, and in aggregate over the 120 units:

1. **Expressiveness**: the fraction of units for which the loop produces any well-formed
   ternary output at all. This is the measurement that decides whether an accuracy number is
   even meaningful.
2. **Accuracy**: the fraction of units whose answer exactly matches the dataset's label.
3. **Exact-match rate**: as (2), but requiring the unit's full output record to be complete
   and valid, not merely correct by accident of an invalid output being coerced.
4. **Coverage**: the fraction of the population fully encoded (100% here, so this is a fixed
   property of the population, reported for completeness).
5. **Invalid outputs**: the count and rate of outputs that are not well-formed ternary
   answers.
6. **End-to-end completion**: the fraction of units that reach a valid answer without an
   execution failure.

Every unit also carries its **answer provenance**: which mechanism produced the answer
(`sir-loop`, `null-control`, `adapter-failure`, `execution-failure`), so no answer can be
misattributed after the fact.

## 8. Failure attribution

Four disjoint categories, never merged:

| category | meaning | whose failure it is |
|---|---|---|
| **encoding exclusion** | the R1 encoder could not encode the unit | the encoder (none in this population) |
| **adapter failure** | no presentation exists within §4.3's rules | the presentation layer / the loop's expressiveness |
| **SiR inference failure** | a well-formed answer that is not the dataset's label | SiR |
| **execution failure** | a crash, timeout, or absent output | the execution environment |

Encoding exclusions are never counted as SiR errors. Execution failures are reported with
their logs and are not silently retried into a better score.

## 9. Interpretation rules, fixed in advance

Applied to the aggregate and, for information, to each depth separately. **No threshold is
selected after seeing the results.**

- **Feasibility DEMONSTRATED** if **both** hold:
  1. **End-to-end completion ≥ 90%** of the 120 units (a well-formed ternary answer), and
  2. aggregate accuracy is **above the majority baseline**, with an exact one-sided binomial
     test against that baseline giving **p < 0.01**, and the **Wilson 95% interval's lower
     bound above the majority rate**.
- **Feasibility NOT DEMONSTRATED** if **either** holds:
  1. **End-to-end completion < 50%** (the loop cannot express the task), or
  2. completion is ≥ 50% but accuracy is **at or below** the majority baseline.
- **INCONCLUSIVE** otherwise: completion between 50% and 90%, or completion ≥ 90% with
  accuracy above the majority rate but not meeting the p < 0.01 / interval condition.

The null-loop control must pass §5.1 for any of these labels to be issued; if it fails, the
run is reported as **invalid**, with no feasibility label at all.

**R2 does not measure general reasoning, does not compare SiR to GPT models, and does not
establish Level 2.** A DEMONSTRATED result means the existing loop can perform shallow
formal reasoning on this population. A NOT DEMONSTRATED result means it cannot, and that
building such a mechanism would be a new research decision, not a repair of this protocol.

## 10. Artefacts and preservation

`results/r2_proofwriter/` (created at execution, never before):

- `preregistration.json` — this document and its sha256;
- `authorization.json` — the owner's execution authorization, bound to that digest;
- `units.jsonl` — one record per unit: id, depth, encoded digests, the answer, its
  provenance, and its validity;
- `null_control.jsonl` — the 120 null-control records;
- `answers_frozen.json` — the 120 answers with their sha256, written **before** labels are
  joined;
- `analysis.json` — the measurements, baselines, intervals, p-values and the resulting label;
- `execution_log.txt`, `R2_REPORT.md` — the run log and the report, with the encoding
  coverage and the unsupported-construction inventory (empty here) attached.

## 11. What R2 will not do

No new reasoning component, no training or fine-tuning, no architecture change, no Prover9
or LLM anywhere in the inference path, no re-run to improve a result, and no retrospective
edit of these rules. The frozen V5.1 and V6 packages and their evidence are untouched.
