# NEXT-1 — Submission for Independent Review

> **THE CORRECTED PACKAGE IS SUBMITTED FOR REVIEW. THE PREVIOUS REVIEW'S
> VERDICT WAS **RETURNED FOR REVISION** AND IS **NOT** AN APPROVAL OF THIS
> PACKAGE.** **THIS PACKAGE HAS A DIFFERENT IDENTITY, AND IT IS THE ARTEFACT
> UNDER REVIEW — NOT THE ONE THE PREVIOUS REVIEWER SAW.**

**NO EXECUTION IS AUTHORISED BY THIS DOCUMENT. NO GRANT EXISTS. ZERO NEXT-1
UNITS HAVE BEEN RUN.**

---

## 1. The exact artefact under review

**THERE ARE TWO IDENTITIES, AND THE REVIEWER MUST REVIEW THE SECOND ONE.**

| | **The preserved package** | **The submitted package** |
|---|---|---|
| **Protocol digest** | **`18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad`** | **`4a36710768e3916dc9488262634359a24f35d4197ebac3d4272500560d562a96`** |
| **What it is** | **THE CORRECTED PACKAGE EXACTLY AS THE OWNER NAMED IT** — THE FOUR MAJOR CORRECTIONS, AND NOTHING ELSE | **THE SAME CORRECTED PACKAGE **PLUS THE D9 RESOLUTION** — THE SOURCE, THE MEASUREMENT BASIS, THE CANDIDATE ANCHORS, AND THE SCOPING** |
| **Immutable by** | **the git tag `next1-prereg-18d787ff`** | **the commit recorded in §7** |

**THE SUBMITTED PACKAGE IS THE ARTEFACT UNDER REVIEW. THE PRESERVED PACKAGE IS
THE REFERENCE POINT AGAINST WHICH THE D9 RESOLUTION SHOULD BE READ AS A DIFF —
THE OWNER ASKED FOR THE CORRECTED PACKAGE TO BE PRESERVED *AND* FOR D9 TO BE
RESOLVED FROM ITS AUTHORITATIVE SOURCE, AND RESOLVING D9 NECESSARILY CHANGES
THE PROTOCOL, SO THE TWO MUST BE DISTINGUISHED RATHER THAN CONFLATED.**

**THE EXACT DIFFERENCE, WHICH IS DECISION-RECORDING AND NOT A DESIGN CHANGE:**

```
 docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md       | 240 +++++++++++++++++++++
 docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md     |  55 +++--
 docs/SIR_NEXT1_REVIEWER_HANDOVER.md                |  25 ++-
 docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md     | 192 +++++++++++++++++
 docs/SIR_PROGRAMME_STATUS_2026-12-11.md            |   3 +-
 scripts/sir_next1_build_preregistration_package.py |  28 +++
 6 files changed, 518 insertions(+), 25 deletions(-)
```

**THE PROTOCOL's OWN DIFF IS **40 LINES ADDED AND 15 REMOVED**, AND EVERY ONE
OF THEM IS IN THE E2 ROW (§4.1), THE D9 PARAGRAPH, OR THE D9 ROW OF THE
DECISION TABLE: **THE THREE NAMED ENDPOINTS, THE SOURCE CITATION CORRECTED
FROM THE RESULTS DOCUMENT TO THE REQUIREMENTS DOCUMENT (WHICH IS ITS ORIGIN),
THE PARAMETER HASH's STATUS AS RECORDED-NOT-TOLERATED, THE MISMATCH
CLASSIFICATION, THE REASON THE NUMBER CANNOT BE DERIVED, THE CANDIDATE
ANCHORS, THE SCOPING, AND THE RULE THAT THE VALUE IS DECLARED BEFORE ANY E2
COMPARISON. **THE 336-UNIT MATRIX, THE AUDIT AND ITS GATE, F1–F7, THE
STATISTICAL PLAN, THE D8 IMPLEMENTATION AND EVERY ACCEPTANCE CRITERION ARE
UNTOUCHED.** **THE REVIEWER SHOULD CONFIRM THAT BY READING THE DIFF, NOT BY
TRUSTING THIS SENTENCE.**

| | |
|---|---|
| **The protocol** | `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` |
| **The manifest** | `authorization/ungranted/sir_next1_preregistration_manifest.json` |
| **The reviewer's packet** | `docs/SIR_NEXT1_REVIEWER_HANDOVER.md` |
| **The checklist** | `docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md` |
| **The D9 source record** | `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md` |
| **The builder's response matrix** | `docs/SIR_NEXT1_INDEPENDENT_REVIEW_REPORT.md` §C.4 |

**THE DIGEST IS THE PROTOCOL's sha256. IT IS PRINTED BY
`scripts/sir_next1_reviewer_handover_check.py` AND RECORDED IN THE MANIFEST.
**IF THE RECOMPUTED DIGEST DOES NOT MATCH, THE PACKAGE HAS MOVED AND THIS
REVIEW DOES NOT APPLY.**

---

## 2. Why this submission exists

**A COLD REVIEWER — WITH NO PRIOR CONTEXT ON THE BUILD — REVIEWED THE EARLIER
PACKAGE AND RETURNED IT FOR REVISION WITH FOUR MAJOR DEFECTS. THAT REVIEW WAS
RIGHT ON ALL FOUR, AND IT FOUND THINGS THE BUILDER's OWN CHECKS HAD MISSED —
INCLUDING AN ARITHMETIC ERROR IN THE COST MODEL AND A LIVE CACHE-BYPASS BUG IN
THE PIN GUARD.** **THE CORRECTED PACKAGE IS THE RESULT OF THAT REVIEW.**

**THE PURPOSE OF THIS SUBMISSION IS TWO-FOLD: TO GIVE THE REVIEWER THE
CORRECTED PACKAGE, AND TO BE EXPLICIT ABOUT WHAT THE EARLIER REVIEW DID AND
DID NOT ESTABLISH — WHICH IS, NOT AN APPROVAL.**

---

## 3. The four corrections the reviewer must verify first

| # | The MAJOR defect | What the reviewer must check | Where |
|---|---|---|---|
| **1** | **THE DESIGN SAID "TEN CELL-CONDITIONS" WHILE THE MATRIX USED THIRTEEN, AND THE AUDIT's OWN ALLOCATION TEXT ADDED UP TO THIRTY UNITS WHILE THE PACKAGE REPORTED TWENTY-FOUR AND THE COST MODEL CHARGED THIRTY UNITS' WORTH OF TIME.** | **That the count is **13** (4 intact cells + 8 C3 arms + 1 C1 dissociation floor) **everywhere it appears** — protocol, manifest, cost estimate, packet — and that **the 24-unit audit allocation now sums to exactly 24**: one per cell-condition (13) + two extra for each of the four attribution-critical arms (8) + two extra for the C3 intact cell (2) + one extra for the C1 floor (1). **And that the builder now REFUSES TO BUILD if the arithmetic does not close.** | §7.2, §7.3, §7.4; the manifest's matrix; `results/sir_next1_design/NEXT1_COST_ESTIMATE.json` |
| **2** | **EVERY D8-BEARING IDENTITY RECORD VIOLATED THE BOUND SCHEMA** — the module emitted `the_pinned_substrate`, which the schema's `additionalProperties: false` forbade — **WHILE THE VERIFIER REPORTED PASS, BECAUSE IT ONLY CHECKED KEY PRESENCE.** | **That a REAL produced record now validates against the bound schema, and that the verifier performs a genuine schema validation rather than a key-presence check.** | `docs/sir_next1/NEXT1_EXECUTION_IDENTITY.schema.json`; `scripts/sir_next1_verify_preregistration_package.py` |
| **3** | **THE D8 PIN WAS ONLY PARTIALLY ENFORCED. A PURGE BUG LEFT `fly.dynamics` CACHED — AND A CACHED MODULE IS INVISIBLE TO `sys.path`, WHICH IS THE EXACT SILENT-OVERRIDE THE PIN EXISTS TO PREVENT.** | **That the purge now deletes the exact dotted names; that **every loaded module** is verified against **its own blob at the pinned commit**, derived from the repository rather than from a pre-enumerated list; that worktree reuse refuses a dirty tree; that both context managers perform the verification their docstrings claim; and that `the_pin=None` is refused.** **AND LOOK FOR NEW GAPS — ESPECIALLY ANY WAY A CACHED OR UNENUMERATED MODULE CAN STILL BYPASS THE PIN.** | `prototypes/sir_next1_substrate_pinning.py`; `prototypes/sir_next1_execution_identity.py`; `tests/test_sir_next1_substrate_pinning.py` |
| **4** | **THE BOUND REVIEW CHECKLIST STILL REVIEWED THE SUPERSEDED 624-UNIT, RESTART-BEARING, A1–A7, D1–D7 DESIGN, SO A REVIEWER FOLLOWING IT WOULD HAVE CHECKED THE WRONG SCOPE AND NEVER CHECKED A8 OR D8.** | **That the checklist is now consistent with the current protocol — 336 units, no restart dimension, 13 cell-conditions, A1–A8, D1–D9 — and that it asks for nothing the protocol no longer contains and omits nothing the protocol now requires.** | `docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md` |

**THE MINOR FINDINGS WERE ALSO FIXED: E2's TOLERANCE (now D9, §4 below), THE
MANIFEST's "INPUTS ARE COMMITTED" CLAIM (now true at blob level, with both
digest forms recorded and both checked), THE HANDOVER's STALE PROVENANCE TABLE
(the packet no longer quotes the manifest's own digest — a bound document cannot
carry the digest of the manifest that binds it), §10.2's "SEVEN" AGAINST EIGHT
CRITERIA (now eight, and the decision table requires A1–A8), THE F7 RECORD's
FORGEABILITY (the claims are now scoped exactly, and the ledger anchor at
creation and the pin are named as the defences), AND THE "BIT-IDENTICAL"
PHRASING (now qualified: the pairs agree exactly on every endpoint and on the
receipts, which is what the analysis consumes; the path and restart metadata
differ, and one pair differs in a `the_control_effect` bookkeeping field).**

---

## 4. D9 — the E2 behavioural tolerance: the one decision the package cannot close

**THE OWNER's INSTRUCTION WAS SPECIFIC: LOCATE THE SOURCE, ESTABLISH ITS
INTENDED TOLERANCE AND MEASUREMENT BASIS, RECORD THE TOLERANCE EXPLICITLY
BEFORE THE EQUIVALENCE RE-PROOF, HAVE THE INDEPENDENT REVIEWER ASSESS WHETHER
THE VALUE IS SCIENTIFICALLY AND TECHNICALLY JUSTIFIED, AND DO NOT SILENTLY
SELECT A CONVENIENT TOLERANCE.**

**WHAT WAS LOCATED:** `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_REQUIREMENTS.md`
§5, `### E2 — BEHAVIOURAL: the ALS's optimiser` (lines 472–481), plus
requirement **R2** (line 506). **THE REQUIREMENTS DOCUMENT IS THE ORIGIN OF THE
REQUIREMENT** — the NEXT-1 protocol had been citing the *results* document,
which only summarises it.

**WHAT THE SOURCE ESTABLISHES — THE MEASUREMENT BASIS, NOW COMPLETE:**

- **THREE NAMED ENDPOINTS: THE PROBE ACCURACY, THE CHANNEL's DELIVERED RATE,
  AND THE BEHAVIOURAL ADAPTATION.** *(The NEXT-1 protocol had omitted these.)*
- **THE PARAMETER HASH, RECORDED PER PATH** — and, verbatim, **"a differing
  hash is a fact to record, not a defect to hide."** **It is recorded, not
  tolerated.**
- **THE MISMATCH CLASSIFICATION**, fixed by the programme's own implementation
  (`THE_PRE_REGISTERED_TOLERANCE`, `tools/sir_acceleration/sir_acceleration.py`
  lines 84–98): **BEHAVIOURAL**, **BOUNDARY-AMPLIFIED**, **BENIGN**. **A
  TOLERANCE IS NOT A PERMISSION FOR THE FIRST TWO CLASSES.**
- **THE PAIRED FORM**, and **R2's rule that the tolerance is declared BEFORE
  the comparison.**

**WHAT THE SOURCE DOES NOT ESTABLISH, AND WHY — FROM THE CODE, NOT BY ASSUMPTION:**

- **THE NUMBER IS NOT IN THE SOURCE.**
- **IT CANNOT BE DERIVED FROM THE PROGRAMME's ARTEFACTS: E2 COMPARES THE ALS's
  GPU PATH AGAINST ITS CPU PATH, AND THE PROGRAMME HAS NO GPU ALS PATH** (the
  engineering evidence states the ALS "is not accelerated"; a repository-wide
  search finds no cuBLAS/CUDA path for it). **WITHOUT A SECOND PATH THERE IS NO
  MEASURED DIVERGENCE DISTRIBUTION, AND A BAND DERIVED FROM NOTHING IS AN
  INVENTED NUMBER WITH A FOOTNOTE.**
- **THE PROGRAMME's OWN PRE-REGISTERED TOLERANCE IS **E1's**, AND EVERY CLAUSE
  OF IT IS `EXACT`** — the substrate's arithmetic admits no band.

**THE TWO OPERATIVE ALS TOLERANCES THAT EXIST ARE RECORDED AS **CANDIDATE
ANCHORS**, NOT AS A SELECTION: `atol=1e-6` (the ALS's embeddings,
`tests/test_als_real.py:80`) and `atol=1e-5` (the ALS's batching-equivalence
logits, `tests/test_als_real.py:183`). **Neither is E2's comparison — one is an
internal consistency check and the other compares two CPU execution shapes of
the same ALS.**

**THE SCOPING FACT THE REVIEWER MUST CONFIRM: **NO NEXT-1 UNIT EXERCISES E2
ON THE CURRENT DESIGN**, BECAUSE THERE IS NO SECOND ALS PATH TO COMPARE
AGAINST. **E1 IS THE CONTRACT ON THE CRITICAL PATH**, ITS TOLERANCE IS EXACT,
**AND D6's COMBINED-TREE RE-PROOF IS AN E1 RE-PROOF.** **THIS IS NOT A WAY OF
AVOIDING THE DECISION, AND IT IS THE ONE PLACE WHERE THE SCOPE COULD BE
MISREAD: THE REVIEWER MUST CONFIRM IT, BOTH BECAUSE IT MAY BE WRONG AND
BECAUSE **IF D6's RE-PROOF IS EVER TO COVER THE ALS's OPTIMISER AS WELL, THEN
D9 MUST BE DECIDED BEFORE D6.**

**THE AGENT HAS NOT SELECTED A VALUE AND WILL NOT.**

---

## 5. What the package still does not claim, and what remains open

- **D1: SETTLED AT 336 UNITS**, with the owner's condition binding — the audit
  is a genuine integrity gate, a mismatch is an incident, it suspends the
  affected execution, and it is never absorbed into statistical variation.
- **D8: SUPPORTED BUT NOT APPROVED.** **What is implemented is the mechanism
  and its tests; what is not yet implemented is the wiring into the execution
  path, which is an implementation deliverable required before execution.**
- **D2–D7 AND D9: OPEN.**
- **EXECUTION: UNAUTHORIZED.** No grant exists; nothing in the package
  authorises a single unit to run; **zero NEXT-1 units have been run**; no
  frozen artefact, result, register entry or bound file was modified; the
  closed SiR-ICE package's 48 bound files are intact.

---

## 6. What the reviewer may and may not do

**MAY:** read every file; run the read-only verifier and handover check; run
the three permitted integrity test files (they execute no experiment); run
read-only git and inspection commands; and deliver a verdict.

**MAY NOT:** modify, create or delete any file in the repository; run any
experiment; commit anything; or treat any part of this submission, the
builder's response matrix, or the previous cold review as an approval.

**THE VERDICT REQUIRED:** **APPROVE**, **APPROVE WITH CONDITIONS**, or
**RETURN FOR REVISION** — with, for every finding, the severity, the exact
file and line, the evidence observed, and what would change the package. **A
REVIEWER WHO COULD NOT CHECK SOMETHING MUST SAY SO: AN UNSTATED GAP READS AS
A PASSED CHECK.**

---

## 7. The preservation record

**THE CORRECTED PACKAGE IS PRESERVED BY AN IMMUTABLE GIT TAG, SO THE OWNER's
NAMED IDENTITY CANNOT MOVE. THE REVIEWER SHOULD VERIFY THE TAG RESOLVES TO THE
COMMIT THAT PRODUCES ITS DIGEST, AND THAT THE SUBMITTED COMMIT IS ITS
SUCCESSOR.**

- **The tag:** `next1-prereg-18d787ff`
- **The tagged commit:** `c211003cceecb061554e88c87d814024a5376474`
- **The digest the tag must produce:** `18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad` — **VERIFIED AT THE TIME OF WRITING**
- **The submitted commit:** recorded in the manifest's `the_commit_containing_the_inputs`, and in §1's digest

**THE VERIFICATION COMMANDS:**

```
git -C "C:/Users/user/SIR program" rev-parse next1-prereg-18d787ff^{commit}
git -C "C:/Users/user/SIR program" show next1-prereg-18d787ff:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
git -C "C:/Users/user/SIR program" show HEAD:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
```

**THE FIRST MUST PRINT `c211003cceecb061554e88c87d814024a5376474`, THE SECOND
MUST PRINT `18d787ff…`, AND THE THIRD MUST PRINT THE SUBMITTED DIGEST
`4a36710768e3916dc9488262634359a24f35d4197ebac3d4272500560d562a96`. IF ANY OF
THEM DOES NOT, THE PACKAGE HAS MOVED AND THIS REVIEW DOES NOT APPLY.**

---

## 8. The one-line summary

**THE CORRECTED PACKAGE IS PRESERVED, ITS ONE UNCLOSABLE DECISION IS DOCUMENTED
WITH ITS SOURCE AND ITS BASIS RATHER THAN PAPERED OVER, AND IT IS SUBMITTED
FOR INDEPENDENT HUMAN REVIEW. NO EXECUTION.**
