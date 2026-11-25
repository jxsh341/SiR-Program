# SLIC-R4 — CORRECTION 2: three defects in the experimental-population path, and a class of gap behind them

**Status: the second authorized Stage B attempt refused before any measurement. No experimental
evidence exists. The path was audited, three defects corrected, the constructed validation
extended, and the instrument re-frozen as freeze #4. A fresh owner authorization is required, as
the owner's own rule specifies.**

## What happened

The owner's fresh grant of 2026-11-25 was recorded against freeze #3, every binding was verified
against the live files, the live verifier accepted the record, and the population, the three
independent executions and the endpoints were confirmed unchanged. The executor then refused
before running anything:

```
TypeError: Object of type bytes is not JSON serializable
```

**No unit ran, no output directory was created, and no experimental evidence exists.**

## The defect, and the class behind it

The crash was a leftover, unused expression in the population staleness check — it hashed bytes
and handed them to `json.dumps`.

But the more important finding is *why* it survived into an authorized run: **that code path had
never been executed by any test.** The staleness check sits after the authorization gate, and
Stage A refuses the experimental population *at that gate* — so no test could ever reach it. The
constructed validation exercised the validation population; the consolidated review exercised the
gate; and the experimental branch itself was untested.

**A line-by-line audit of that path found two further latent defects in the same place:**

| defect | why it mattered |
|---|---|
| the analyser's evaluated-fraction denominator was `len(shadow) / len(shadow)` — always 1.0 | the preregistered minimum-evaluated-fraction guard could never fire; an incomplete run would have been scored as complete |
| the analyser's E3 promotion check read `row.get("shadow_promoted")`, a key no record contains | **the safety check was vacuous** — it could never detect a promoted shadow conclusion. This is the same class of error as R2's INC-7, where a passing guard tested nothing. |

## The corrections

1. The leftover expression was **removed**.
2. The population staleness check was **extracted into a directly testable function**,
   `verify_experimental_population`, which accepts the real manifest and refuses a stale source
   digest, a wrong size, a wrong unit-id set, a wrong population digest and a wrong group set —
   all exercised by the validation suite **without executing the population**.
3. The analyser's denominator now uses the **authorized** population from the execution log.
4. The analyser's E3 check now reads the **measured** promotion ledger from the non-interference
   instrumentation.

**No measurement logic changed.**

## Closing the class, not just the symptom

Because the failure mode was *uncovered shapes*, the constructed validation was extended from
five cases to **eight**, covering shapes the experimental population contains but the constructed
set did not:

| case | shape | result |
|---|---|---|
| **VAL-06** | a rule with **two bound variables** (cartesian grounding) | production derives it; the shadow's grounding matches; nothing added |
| **VAL-07** | a rule with a **conjunctive body** | production derives it; nothing added |
| **VAL-08** | a rule with a **negated body literal** | SLIC-1 has no closed-world assumption, so production answers `Uncertain`; the shadow discovers the route and **agrees with production rather than assuming a closed-world reading** — it derives nothing |

VAL-08 matters most: it is the case where a careless shadow would have invented a conclusion.

## Revalidation on the corrected bytes

| evidence | result |
|---|---|
| the constructed validation was re-run | **PASS** — 8/8 cases as specified; 61 additional literals in the H2 case; recovery claimed only on a verified certificate |
| the analyser re-ran on the corrected run | **PASS** — E1–E5 and the verdict from the run's own evidence |
| the implementation validation | **17/17 PASS** (three new: the directly-testable population check, the analyser's denominator and promotion check, and the extended constructed set) |
| the consolidated Stage B review | **7/7 PASS** |
| the instrument was re-frozen | **freeze #4** |
| all superseded freezes | **retained as historical records** — first, second and third issue |
| the proposal package | **unchanged**, so the Stage A grant remains valid |
| the R1–R3 baseline | untouched; all freezes PASS |

## Why the experiment is still held

The executor and the analyser are digest-bound, so the corrected instrument is a **different
instrument** from the one the grant named. Executing it under the stale binding would be the
semantic-equivalence substitution the owner refused in INC-6.

The authorization record has been **replaced with a fresh record bound to the corrected digests,
both flags false, no approver** — prepared, disclosed and unsigned, awaiting the owner's fresh
grant. Its `correction_disclosure` block records the finding, the audit finding, the fixes, the
coverage added, and the retention of all three superseded freezes.

**The scientific position is unchanged: no experimental evidence exists, and nothing has been
measured on R4's population.**
