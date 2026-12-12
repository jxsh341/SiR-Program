# NEXT-1 — Independent Review Handover

> **THE ENTRY POINT FOR THE INDEPENDENT REVIEWER. **THIS DOCUMENT, THE
> VERIFICATION SCRIPT AND THE COMPANION DOCUMENTS ARE **NOT BOUND INPUTS** OF
> THE PACKAGE UNDER REVIEW, **SO THAT PREPARING THE REVIEW CANNOT MOVE THE
> REVIEW TARGET.**
> **THE REVIEW TARGET IS NOW THE TAG `next1-prereg-submitted-r2` — **THE PACKAGE AS REVISED
> AFTER THE **SOURCE-LEVEL TECHNICAL REVIEW** OF 2026-12-12, WHICH RETURNED THE PREVIOUSLY
> SUBMITTED PACKAGE FOR REVISION. **THE TWO PRESERVED IDENTITIES — `next1-prereg-18d787ff`
> AND `next1-prereg-submitted` — ARE **UNCHANGED**, AND **THE REVIEW THAT PRODUCED THE
> FINDINGS **CANNOT** BE THE REVIEW OF THIS PACKAGE: **A CORRECTION REQUIRES A NEW IDENTITY
> AND A NEW REVIEW.**

---

## 1. What you are reviewing

| | |
|---|---|
| **The protocol digest** | **`e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`** |
| **The immutable tag** | **`next1-prereg-submitted-r2`** |
| **The commit** | **`603bb09db186506cef8bafc4a3ee36824cccb1d4`** |
| **The preserved earlier identity** | **`next1-prereg-18d787ff`** @ `c211003cceecb061554e88c87d814024a5376474`, digest `18d787ff…` — **PRESERVED, NOT REPLACED** |
| **The repository** | `C:/Users/user/SIR program` |
| **The manifest** | `authorization/ungranted/sir_next1_preregistration_manifest.json` — **UNDER `ungranted/`: IT AUTHORIZES NOTHING** |

**THE REVIEW MUST BE BY A HUMAN WHO NEITHER BUILT THE PACKAGE NOR PARTICIPATED
AS A SUBAGENT.** **TWO COLD AGENT REVIEWS FOUND FOUR MAJOR DEFECTS THAT THE
PACKAGE's OWN VERIFIER PASSED CLEANLY — **WHICH IS THE EVIDENCE THAT AN AGENT
IS NOT AN INDEPENDENT REVIEWER, AND THAT A THIRD ONE WOULD BE WORSE.**

---

## 2. How to verify — one command

```bash
cd "C:/Users/user/SIR program"
env -u PYTHONPATH -u PYTHONNOUSERSITE \
  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  scripts/sir_next1_reviewer_verification.py
```

**THE SCRIPT **PERFORMS** THE VERIFICATION RATHER THAN DESCRIBING IT, AND IT
DOES NOT ASK YOU TO TRUST ANYTHING THE BUILDER WROTE:**

1. **IT RECOMPUTES THE IDENTITY** — both tags, both commits, both digests, and
   the manifest's agreement with the protocol's own sha256.
2. **IT RUNS THE PACKAGE's OWN VERIFIER IN THE MAIN WORKING TREE.**
3. **IT MATERIALISES A FRESH WORKTREE OF THE SUBMITTED TAG** IN A TEMPORARY
   DIRECTORY — **so you never have to build one by hand — **AND RUNS THE
   PACKAGE's OWN VERIFIER THERE.**
4. **IT RECONCILES THE TWO RESULT SETS AND CLASSIFIES EVERY FAILURE**, WITH
   THE EVIDENCE, AS **GENUINE PACKAGE DEFECT** OR **ENVIRONMENT-DEPENDENT** —
   **AND IT WAIVES NEITHER.** **THE CLASSIFICATION IS DERIVED, NOT ASSERTED:**
   for each failing file the main tree's working-tree bytes are compared
   against **the blob at the reviewed commit**, and the verdict is
   ENVIRONMENT-DEPENDENT **only** when the normalised form matches the blob
   exactly. **A FAILURE THAT CANNOT BE CLASSIFIED IS REPORTED AS GENUINE — THE
   DEFAULT IS THE STRICTER VERDICT.**
5. **IT LISTS THE HISTORICAL ARTEFACTS THAT A FRESH CHECKOUT CANNOT CONTAIN**,
   with the per-arm breakdown.
6. **IT RUNS THE CHECKOUT-INDEPENDENT CHECKS IN THE FRESH CHECKOUT** — the
   protocol digest, the manifest's blob bindings, the identity schema, the
   mandatory pin, the cross-document consistency check, and the three permitted
   integrity test files.
7. **IT READS THE DECISION AND IMPLEMENTATION INVENTORIES **FROM THE PACKAGE
   ITSELF**, so that your view of what the package claims does not depend on
   the builder's documents.

**IT EXECUTES NO EXPERIMENT AND MODIFIES NOTHING IN THE REPOSITORY.**

### 2.1 The identity check, if you prefer to do it by hand

```bash
git -C "C:/Users/user/SIR program" rev-parse next1-prereg-submitted-r2^{commit}
git -C "C:/Users/user/SIR program" show next1-prereg-submitted-r2:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
git -C "C:/Users/user/SIR program" show next1-prereg-18d787ff:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
```

**MUST PRINT: `603bb09db186506cef8bafc4a3ee36824cccb1d4`, THEN
`e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`, THEN
`18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad`.**
**IF ANY DOES NOT, THE TARGET HAS MOVED AND THE REVIEW DOES NOT APPLY.**

---

## 3. What you will see, and what it means — **neither category is waived**

**IN THE MAIN WORKING TREE THE PACKAGE's VERIFIER PASSES.** **IN A FRESH
CHECKOUT OF THE SUBMITTED TAG IT REPORTS **28 FAILURES.**** **THE PROCEDURE
SHOWS YOU WHY, PER FILE, WITH THE EVIDENCE:**

| The class | The count | The cause, as the procedure evidences it |
|---|---|---|
| **THE SiR-ICE CLOSED PACKAGE's BOUND FILES** | **26** | **THE CONTENT IS IDENTICAL TO THE REVIEWED COMMIT AND DIFFERS ONLY IN LINE ENDINGS.** `git ls-files --eol` reports `i/lf w/crlf attr/text eol=lf` **in the main tree**: the main tree carries CRLF while a fresh checkout materialises LF **from the same blob**. **THE NORMALISED FORM MATCHES THE BLOB EXACTLY IN EVERY CASE** |
| **`scripts/m1_repeatability.py`** (one of the NEXT-1 package's own 20 bound inputs) | **1** | **THE SAME PHENOMENON. THE BLOB FORM MATCHES 20 OF 20; ONLY THE WORKING-TREE FORM DIFFERS** |
| **THE SiR-ICE SCOPE INVENTORY** | **1** | **THE 240 HISTORICAL `cell_run.json` ARTEFACTS ARE NOT IN GIT** — 240 on disk, **1** tracked path (`results/sir_ice_runs/CONTROL_EXECUTION_SUMMARY.json`), **0 in a fresh checkout**. **THE PER-ARM BREAKDOWN IS IN THE PROCEDURE's OUTPUT: C0, C1, C2, C3 AND SIX C3 ARMS, 24 ARTEFACTS EACH** |

**THE CLASSIFICATION IS YOURS TO ACCEPT OR REJECT.** **THESE ARE **VERIFICATION
FAILURES** THAT THE PACKAGE **DOES NOT CURRENTLY DECLARE**, AND THE REVIEWER
MUST DECIDE WHETHER TO (i) ACCEPT THE EXPLANATION, (ii) REQUIRE THE PACKAGE TO
BE CORRECTED — **WHICH WOULD REQUIRE A NEW IDENTITY AND A NEW REVIEW** — OR
(iii) REQUIRE A DIFFERENT VERIFICATION BASIS. **THE PROCEDURE DOES NOT WAIVE
THEM FOR YOU.**

**AND WHAT **IS** CHECKOUT-INDEPENDENT, VERIFIED BY THE PROCEDURE **IN THE
FRESH CHECKOUT**: the protocol digest, the manifest's 20/20 blob bindings, the
manifest's D1–D9 decision list, a real produced identity record validating
against the bound schema, the pin being refused when absent, the cross-document
consistency check firing on an injected stale count, and the three permitted
integrity test files.

---

## 4. The decisions — every one needs an explicit disposition from you

**A DISPOSITION IS ONE OF: **SETTLED**, **OPEN — REMAINING OPEN**, **SETTLED BY
THIS REVIEW (with the value stated)**, OR **NOT SUPPORTED (with the reason)**.
**"NO COMMENT" IS NOT A DISPOSITION.**

| | The decision | The state in the package | **Your disposition** |
|---|---|---|---|
| **D1** | **THE UNIT COUNT AND ITS COST** | **SETTLED BY THE OWNER 2026-12-11 AT 336 UNITS**, with the audit-gate condition binding (a mismatch is an incident, suspends the affected execution, and is never absorbed into statistical variation) | — |
| **D2** | **THE CONTROL-COMPLIANCE CI BOUND** — the magnitude criterion's +0.10 is inherited; the CI upper bound of **+0.25** is new | **OPEN — reviewer's decision** | |
| **D3** | **THE IDENTITY-DISSOCIATION MAPPING POLICY** — regenerated per seed or fixed across the run | **OPEN — implementation choice, to be recorded before execution** | |
| **D4** | **THE PUBLISHED PERMUTATION SEED** for the block order | **OPEN — to be fixed at package build** | |
| **D5** | **THE OUTCOME-BLIND DRIVE DERIVATION** (F6): cue-matched and label-blind, with the contingency published as the acceptance test | **OPEN — implementation choice, criterion fixed** | |
| **D6** | **THE COMBINED-TREE EQUIVALENCE RE-PROOF** — its cost and scheduling | **OPEN — owner's scheduling decision** | |
| **D7** | **THE REGISTER ENTRY** — applied now or folded into the rebuild | **OPEN — owner's decision** | |
| **D8** | **THE SUBSTRATE PINNING** | **OPEN — pending independent approval** | |
| **D9** | **THE E2 BEHAVIOURAL TOLERANCE AND THE PER-PATH PARAMETER-HASH COMPARISON PROCEDURE** | **OPEN — the source and the basis are established; **THE NUMERIC VALUE IS NOT, AND HAS NOT BEEN SELECTED** | |

### 4.1 D8 — two questions, not one

| | |
|---|---|
| **IS THE PINNING **MECHANISM** SUFFICIENT?** **THE PROCEDURE'S FRESH-CHECKOUT SECTION CHECKS THE MECHANISM'S ENFORCEMENT POINTS; THE DETAILED PROBES ARE IN THE COMPANION VERIFICATION RECORD.** **YOU MUST CONFIRM FROM THE CODE, NOT FROM ANY DOCUMENT OF THE BUILDER's** | |
| **WHAT EXECUTION-PATH WIRING REMAINS OUTSTANDING?** (§5) **AND CAN D8 BE APPROVED **WITH THE WIRING OUTSTANDING AS A PRE-EXECUTION COMMITMENT**, **OR MUST IT BE COMPLETE FIRST?** | |

### 4.2 D9 — the four questions, and what you must not be asked to do

| # | The proposition | **Your disposition** |
|---|---|---|
| **a** | **E2 HAS THREE BEHAVIOURAL ENDPOINTS AND A PARAMETER-HASH RECORD** — the source requirement names the **probe accuracy, the channel's delivered rate, the behavioural adaptation**; the parameter hash is **recorded, not tolerated** ("a differing hash is a fact to record, not a defect to hide") | |
| **b** | **NO GPU ALS PATH HAS BEEN BUILT OR EXECUTED** — the ALS's repository does contain device-selection code, but no GPU ALS path was ever built or run; ALS acceleration is marked "OUT OF SCOPE" and the engineering evidence records the GPU backend withdrawn ("a GPU would make it slower") | |
| **c** | **THE CURRENT NEXT-1 DESIGN DOES NOT EXERCISE E2** — E2 compares two ALS paths, the programme has one, every NEXT-1 unit runs the ALS on that single path; **E1 is the contract on the critical path** and D6's re-proof is an E1 re-proof | |
| **d** | **D9 MUST BE RESOLVED BEFORE ANY FUTURE D6 SCOPE THAT INCLUDES THE ALS OPTIMISER** | |

**AND YOU MUST STATE WHETHER THE SCOPING IN (c) IS A CORRECT DESCRIPTION OF THE
PROGRAMME's STATE **OR** A MEASUREMENT IN DISGUISE — **THAT IS, WHETHER IT IS A
WAY OF AVOIDING A DECISION THE DESIGN STILL REQUIRES.****

**NO NUMERIC TOLERANCE HAS BEEN SELECTED AND NONE MAY BE INFERRED AS APPROVED.**
**THE TWO OPERATIVE ALS TOLERANCES IN THE PROGRAMME — `atol=1e-6` (embeddings)
AND `atol=1e-5` (batching-equivalence logits) — ARE **CANDIDATE ANCHORS**, NOT
A SELECTION, AND NEITHER IS E2's COMPARISON.** **IF YOU PROPOSE A VALUE, STATE
THE DERIVATION AND SAY WHETHER IT COULD BE DERIVED FROM THE PROGRAMME's
EVIDENCE AT ALL** (the honest answer is **no**: there is no measured
CPU-versus-GPU divergence distribution, because no GPU ALS path exists).

---

## 5. The outstanding implementation requirements — not decisions, and not optional

**THE PACKAGE IS **NOT** EXECUTION-READY WHILE ANY OF THESE REMAINS OUTSTANDING,
AND NO REVIEW CLOSES THEM.**

| # | The requirement | The state |
|---|---|---|
| **I1** | **THE EXECUTION PATH IS WIRED TO THE PIN** — the harness calls the pinned loaders with the pinned root and the guard's verification, so the pin is **enforced in the execution**, not only available in the library | **NOT DONE** |
| **I2** | **EACH UNIT's IDENTITY RECORD AND RECEIPT DIGESTS ARE APPENDED TO THE HASH-CHAINED RUN LEDGER **AT CREATION**, before the artefact is finalised | **NOT DONE** |
| **I3** | **THE HARD-CODED LIVE-PATH INJECTION IN `scripts/m1_repeatability.py` IS REPLACED** | **NOT DONE** |
| **I4** | **EVERY F1–F7 CORRECTION IS **PROVED ON THE DOUBLES** before any real unit is run.** The manifest records: **"NONE OF THESE CHANGES HAS BEEN MADE"** | **NOT DONE** |
| **I5** | **THE AUDIT's ALLOCATION IS FIXED IN THE PACKAGE BEFORE ANY UNIT RUNS** | **THE ALLOCATION IS WRITTEN OUT AND SUMS TO 24; THE GATE IS IN THE PROTOCOL** |
| **I6** | **D4's PERMUTATION SEED IS PUBLISHED IN THE MANIFEST BEFORE EXECUTION** | **NOT DONE** |
| **I7** | **D6's FULL-LENGTH COMBINED-TREE EQUIVALENCE RE-PROOF** passes, with the path gate green and the mutation caught | **NOT DONE** — **and it is an E1 re-proof** |
| **I8** | **THE REGISTER ENTRY (D7) IS APPLIED** | **NOT DONE** |
| **I9** | **THE VERIFICATION IS RE-EXPRESSED IN A CHECKOUT-INDEPENDENT FORM** (§3) | **NOT DONE** |

---

## 6. Your permissions

**MAY:** read every file; run the verification script and the package's two
read-only check scripts; run **only** these three test files (they execute no
experiment): `tests/test_sir_next1_execution_identity.py`,
`tests/test_sir_next1_substrate_pinning.py`,
`tests/test_sir_next1_substrate_compatibility.py`; use read-only git and
inspection commands; **materialise the tag into a scratch worktree for
inspection**; and deliver findings and dispositions.

**MAY NOT:** modify, create or delete any file in the repository; **run any
experiment**; commit anything; **change the review target**; or treat the
builder's documents, the verification record or the two cold agent reviews as
an approval.

**YOUR VERDICT MUST BE: **APPROVE**, **APPROVE WITH CONDITIONS**, OR **RETURN
FOR REVISION** — with, for every finding, the severity, the exact file and
line, the evidence observed and what would change the package; **plus a
disposition for every decision in §4; plus an answer to each of D9-a to D9-d;
plus a separate list of the outstanding implementation requirements.**

**THE VERDICT AUTHORIZES NOTHING. **NO NEXT-1 UNIT MAY RUN UNDER IT: THE
MANIFEST LIVES UNDER `authorization/ungranted/`, AND A SEPARATE GRANT NAMING
THE PACKAGE DIGEST, THE PROTOCOL DIGEST AND THE UNIT COUNT IS REQUIRED. **THE
REVIEW IS NOT THAT GRANT.**

---

## 7. The companion documents

| | |
|---|---|
| **`docs/SIR_NEXT1_INDEPENDENT_REVIEW_REQUEST.md`** | The detailed request: the identity, the full four-proposition D9 assessment, the D1–D9 disposition table, the nine implementation requirements, and the warning about the fresh-checkout failures |
| **`docs/SIR_NEXT1_INDEPENDENT_VERIFICATION_RECORD.md`** | The builder's independent verification of the submitted tag, with the probe evidence, and the defects / unresolved decisions / implementation requirements reported separately |
| **`docs/SIR_NEXT1_REVIEWER_HANDOVER.md`** | The package's own reviewer packet (a bound input of the package) |
| **`docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md`** | The package's own review checklist (a bound input) — **reissued against the current design** |
| **`docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md`** | D9's source, measurement basis, candidate anchors and scoping (a bound input) |

**THE FIRST TWO ARE THE BUILDER's ACCOUNT AND ARE **NOT** EVIDENCE OF
INDEPENDENT REVIEW — **THE VERIFICATION SCRIPT IS THE REPRODUCIBLE EVIDENCE,
AND IT RUNS THE COMPARISON ITSELF.**

---

## 7a. Two unbound analyses the reviewer asked for

**BOTH ARE **UNBOUND**: **NEITHER IS PART OF THE PACKAGE UNDER REVIEW, AND
NEITHER CHANGES IT. **THEY WERE PRODUCED **IN RESPONSE TO THE REVIEWER's OWN
QUESTIONS**, **AND THEY ARE NOT REVIEW MATERIAL — **THEY ARE THE BUILDER's
ANALYSES, **FOR THE REVIEWER TO CHECK.**

| | The document | What it contains |
|---|---|---|
| **1** | **`docs/SIR_NEXT1_D3_D5_AND_LEDGER_ANALYSIS_2026-12-12.md`** | **THE ANSWERS TO THE REVIEWER's FOUR D3/D5 QUESTIONS AND TO THE LEDGER QUESTION. **IT CONCEDES THAT **THE PACKAGE's CURRENT D3/D5 TEXT **DOES NOT MEET THE REVIEWER's OWN STANDARD** — **THAT THE DEVIATION TEST IS COMPUTED FROM THE GENERATOR's OUTPUT AND THEREFORE CONFIRMS THE GENERATOR's ASSUMPTIONS RATHER THAN THE EXECUTION's REALISED INDEPENDENCE. **IT SUPPLIES THE CORRECTED TEST DESIGNS (THE REALISED-RECORD TEST, THE EIGHT EDGE CASES, AND THE PERMUTATION TEST FOR D5), **AND IT PROVES — **BY RUNNING IT** — **THAT THE LEDGER **CANNOT** DETECT A FULL COORDINATED REWRITE OF **ITSELF**, **WITH THE CLOSURE SPECIFIED (A COMMITTED ANCHOR FILE)** |
| **2** | **`docs/SIR_NEXT1_RUNTIME_ENGINEERING_ASSESSMENT_2026-12-12.md`** | **THE SEPARATE RUNTIME WORKSTREAM: **THE MEASURED PER-UNIT TIMES, **THE MEASURED DISPATCH COUNT (EXACTLY 2,055 PER UNIT), **THE MEASURED VERIFICATION COST (0.82 s PER CALL → **28.1 MIN PER UNIT**, **+10.6% TO +24.9%**, **+157.3 h ACROSS THE CAMPAIGN**), **THE MEASURED INITIALISATION (6 s) AND MEMORY (240 MB PER WORKER), **THE MACHINE'S TOPOLOGY, **THE SAFE-CONCURRENCY CONSTRAINTS, **AND **THE TWO BLOCKERS THAT MEASUREMENT FOUND: **THE PINNED WORKTREE LACKS THE SUBSTRATE's 654 MB UNTRACKED DATA, **AND THE LIVE SUBSTRATE TREE HAS MOVED PAST SiR's INTEGRATION CODE — **SO **THE EXECUTION PATH CANNOT RUN TODAY, IN EITHER MODE** |

**AND THE THIRD UNBOUND DOCUMENT, **ADDED 2026-12-12: **`docs/SIR_NEXT1_PACKAGE_VERIFICATION_FAILURES_2026-12-12.md`**
— **THE TRACEABLE ASSURANCE RECORD OF THE PACKAGE's VERIFICATION FAILURES. **IT
LISTS **EVERY** FAILURE **IN FULL** — **THE EXACT TEXT, **THE VERDICT, **THE
CAUSE **AND** THE EVIDENCE — **AND IT IS GENERATED BY CALLING **THE REVIEWER's
OWN CLASSIFIER **AND** THE PACKAGE's OWN VERIFIER, **SO **IT CANNOT DRIFT FROM
THE VERDICT THE REVIEWER WILL SEE.**** **THE 28 ENVIRONMENT-DEPENDENT FAILURES
**ARE NOT WAIVED** — **THEY REMAIN VISIBLE **IN THE TABLE, **AND **THE PHRASE
"ZERO GENUINE DEFECTS" **IS **NOT **A REVIEW VERDICT.** **THE RECORD ALSO STATES
THE **PORTABILITY BOUNDARY** OF THE COLD-CHECKOUT EVIDENCE: **THE RUN WAS
MACHINE-LOCAL, **AND **IT DOES **NOT** YET ESTABLISH **A PORTABLE
REPRODUCTION.**

**AND THE RECOMMENDATION IN BOTH IS THE SAME: **DO NOT CHANGE THE FROZEN
PACKAGE NOW. **THE PACKAGE IS UNDER REVIEW; **EVERY OPTION THAT WOULD RECOVER
THE 157.3 h IS A PROTOCOL CHANGE THAT AFFECTS THE EXECUTION IDENTITY AND NEEDS
A NEW PACKAGE, A NEW IDENTITY AND A NEW REVIEW — **AND THE TWO BLOCKERS ARE
NOT OPTIMISATIONS AT ALL, **BUT IMPLEMENTATION WORK THAT MUST HAPPEN BEFORE ANY
UNIT RUNS ANYWAY.**

## 8. One-line summary

**THE SUBMITTED PACKAGE IS PRESERVED AND UNCHANGED AT
`next1-prereg-submitted-r2` / `e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`;
THE EARLIER IDENTITY IS PRESERVED AT `next1-prereg-18d787ff`; ONE COMMAND
REPRODUCES THE IDENTITY, THE FRESH-CHECKOUT COMPARISON, THE CLASSIFICATION OF
EVERY FAILURE, THE CHECKOUT-INDEPENDENT CHECKS, AND THE PACKAGE's OWN
DECISION AND REQUIREMENT INVENTORIES; **D1 IS SETTLED AND D2–D9 NEED YOUR
EXPLICIT DISPOSITION; I1–I9 REMAIN OUTSTANDING; AND NO NEXT-1 UNIT, NO
EXECUTION AND NO AUTHORIZATION IS GRANTED.**
