# NEXT-1 — Submission for Independent Review

> **THIS PACKAGE IS THE RESPONSE TO THE **SOURCE-LEVEL TECHNICAL REVIEW** OF
> 2026-12-12, WHICH RETURNED THE PREVIOUSLY SUBMITTED PACKAGE FOR REVISION
> WITH **THREE CRITICAL DEFECTS AND TWO MAJOR IMPLEMENTATION REQUIREMENTS.**
> **IT HAS A DIFFERENT IDENTITY, AND IT IS THE ARTEFACT UNDER REVIEW — NOT THE
> ONE THAT REVIEWER SAW.** **THE REVIEW THAT PRODUCED THESE FINDINGS **CANNOT**
> BE THE REVIEW OF THIS PACKAGE: **A CORRECTION REQUIRES A NEW IDENTITY AND A
> NEW REVIEW.** **THE TWO PRESERVED IDENTITIES ARE UNCHANGED.**

**NO EXECUTION IS AUTHORISED BY THIS DOCUMENT. NO GRANT EXISTS. ZERO NEXT-1
UNITS HAVE BEEN RUN.**

---

## 1. The exact artefact under review

**THERE ARE TWO IDENTITIES, AND THE REVIEWER MUST REVIEW THE SECOND ONE.**

| | **The preserved package** | **The submitted package** | **The package under review now** |
|---|---|---|---|
| **Protocol digest** | **`18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad`** | **`350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33`** | **NOT QUOTED HERE — **IT IS A LIVE DIGEST AND THIS DOCUMENT IS A BOUND INPUT OF THE PACKAGE IT DESCRIBES; **THE REVIEWER RECOMPUTES IT WITH THE HANDOVER CHECK AND COMPARES IT WITH THE MANIFEST** |
| **What it is** | **THE CORRECTED PACKAGE EXACTLY AS THE OWNER NAMED IT** — THE FOUR MAJOR CORRECTIONS, AND NOTHING ELSE | **THE SAME CORRECTED PACKAGE **PLUS THE D9 RESOLUTION** — THE SOURCE, THE MEASUREMENT BASIS, THE CANDIDATE ANCHORS, THE SCOPING — **PLUS THE FIXES TO THE SECOND COLD REVIEW's FINDINGS** |
| **Immutable by** | **the git tag `next1-prereg-18d787ff`** | **the git tag `next1-prereg-submitted`** | **the tag named in §7 — **AND IT IS **NOT** THE TAG OF EITHER PRESERVED IDENTITY** |

**THE REVIEW IDENTITY HAS MOVED **THREE** TIMES SINCE THE OWNER NAMED ONE, AND
EVERY MOVE WAS REVIEW-DRIVEN: **THE FIRST WAS THE D9 RESOLUTION, THE SECOND WAS
THE SECOND COLD REVIEW's VERDICT OF **RETURN FOR REVISION**, **AND THE THIRD IS
THE **SOURCE-LEVEL TECHNICAL REVIEW's** VERDICT OF **RETURN FOR REVISION** ON
THE SUBMITTED PACKAGE.** **THE REVIEWER RECEIVES THE **FOURTH** IDENTITY, AND
THE DIFF AGAINST THE **SUBMITTED** ONE IS THE COMPLETE RECORD OF WHAT THE
TECHNICAL REVIEW CHANGED. **THE TWO PRESERVED IDENTITIES ARE **UNCHANGED**, AND
THEIR TAGS STILL RESOLVE TO EXACTLY WHAT THEY RESOLVED TO BEFORE.**

**THE SUBMITTED PACKAGE IS THE ARTEFACT UNDER REVIEW. THE PRESERVED PACKAGE IS
THE REFERENCE POINT AGAINST WHICH THE D9 RESOLUTION SHOULD BE READ AS A DIFF —
THE OWNER ASKED FOR THE CORRECTED PACKAGE TO BE PRESERVED *AND* FOR D9 TO BE
RESOLVED FROM ITS AUTHORITATIVE SOURCE, AND RESOLVING D9 NECESSARILY CHANGES
THE PROTOCOL, SO THE TWO MUST BE DISTINGUISHED RATHER THAN CONFLATED.**

**THE EXACT DIFFERENCE, WHICH IS DECISION-RECORDING AND NOT A DESIGN CHANGE:**

```
 authorization/ungranted/sir_next1_preregistration_manifest.json | 123 ++--
 docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md                    | 243 +++++++
 docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md                  |  78 ++-
 docs/SIR_NEXT1_INDEPENDENT_REVIEW_REPORT.md                     |  56 +-
 docs/SIR_NEXT1_REVIEWER_HANDOVER.md                             |  77 ++-
 docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md                  | 231 +++++++
 docs/SIR_PROGRAMME_STATUS_2026-12-11.md                         |   3 +-
 docs/sir_next1/NEXT1_UNIT_ENVELOPE.schema.json                  | 721 ++++++++++++-----
 results/sir_next1_design/NEXT1_COST_ESTIMATE.json                |   2 +-
 scripts/sir_next1_build_preregistration_package.py              |  46 ++-
 scripts/sir_next1_verify_preregistration_package.py             |  76 +++
 tests/test_sir_next1_substrate_pinning.py                       | 124 ++++
 12 files changed, 1442 insertions(+), 338 deletions(-)
```

**THE PROTOCOL's OWN DIFF IS **59 LINES ADDED AND 19 REMOVED**, AND EVERY ONE
OF THEM IS IN THE E2 ROW (§4.1), THE D9 PARAGRAPH, THE D9 ROW OF THE DECISION
TABLE, THE THIRTEEN-CELL-CONDITION RESIDUALS, THE D8 ENFORCEMENT STATEMENT, OR
THE §14.3.1 HEADING: **THE THREE NAMED ENDPOINTS, THE SOURCE CITATION CORRECTED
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

---

---

## 3b. The technical review's findings — **what this edition fixes, and what the reviewer must check first**

**A SOURCE-LEVEL TECHNICAL REVIEW OF THE SUBMITTED PACKAGE (`350c40fe…`)
RETURNED IT FOR REVISION. **ITS VERDICT IS **RETURN FOR REVISION**, AND IT IS
A VERDICT ON **THE PACKAGE THE REVIEWER NAMED** — **SO THE SUBMITTED PACKAGE
IS NOT APPROVED EITHER.**

**THE THREE CRITICAL FINDINGS WERE ALL ABOUT **WHO WAS ALLOWED TO SAY THAT THE
PIN HAD BEEN VERIFIED** — **WHICH IS THE DIFFERENCE BETWEEN A MECHANISM AND AN
ENFORCEMENT.**

| # | Severity | The finding | What this edition does | What the reviewer must check |
|---|---|---|---|---|
| **T1** | **CRITICAL** | **THE FABRICATED PIN-VERDICT BYPASS.** `resolve_execution_identity` accepted a caller-supplied `the_pin_verification` whenever its verdict said `PINNED`; **recomputing the pin record's own digest does not establish that the loaded modules were verified**; **and the package verifier itself supplied a synthetic pin record and a fabricated verdict, which demonstrated nothing about the mechanism** | **CALLER-ASSERTED VERDICTS ARE NO LONGER ACCEPTED. **THE EVIDENCE IS **SEALED** — PRODUCED ONLY BY THE PINNING OPERATION — **BOUND TO THE EXACT PIN RECORD**, AND **THE RESOLVER RE-PERFORMS THE VERIFICATION ITSELF**, SO STALE, INCOMPLETE, MISMATCHED OR FORGED EVIDENCE IS REFUSED. **THE VERIFIER's TWO SUCCESSFUL TESTS NOW USE **A GENUINE TEMPORARY GIT REPOSITORY, A REAL PINNED WORKTREE, A REAL IMPORTED MODULE AND THE REAL VERIFICATION OPERATION** | **That the resolver refuses a plain `{"the_verdict": "PINNED"}`; **that the evidence is sealed and bound to the pin record; **that the resolver re-verifies rather than trusting the evidence; **and that the package's own successful test uses a REAL repository rather than a synthetic pin.** **THE REVIEWER SHOULD TRY TO FORGE AN IDENTITY, BECAUSE THAT IS THE TEST** |
| **T2** | **CRITICAL** | **THE VERIFICATION RAN AFTER THE EXPERIMENT.** The pin context managers performed their verification in their `finally` blocks, so a failure could not prevent the dispatch | **THE VERIFICATION IS A GATE **IN FRONT OF** THE DISPATCH: **THE CONTEXT MANAGER YIELDS A `PinnedExecution`; **THE DISPATCH IS REFUSED UNLESS THE PRE-DISPATCH VERIFICATION PASSED; **THE VERIFICATION IS RE-PERFORMED AT THE MOMENT OF EVERY CALL**; **THE POST-EXECUTION VERIFICATION IS RETAINED** TO DETECT A CHANGE MADE DURING THE EXECUTION; **AND A FAILED POST-EXECUTION VERIFICATION PREVENTS THE ARTEFACT's FINALISATION AND ACCEPTANCE** | **That a dispatch without a passed pre-dispatch verification is **refused**; **that a substitution between the verification and the call is caught **before** the call; **and that a failed post-execution verification leaves **no artefact** |
| **T3** | **CRITICAL** | **THE SCHEMA ALLOWED A NULL PIN.** The runtime resolver required a pin while the bound schema permitted `null` and did not require the property | **THE SCHEMA IS VERSION 2: `the_pinned_substrate` IS **REQUIRED** AND **NOT NULLABLE**, THE PIN's OWN SHAPE IS SPECIFIED, **AND EVERY PRODUCED RECORD IS VALIDATED WITH A REAL VALIDATOR.** **NO LEGACY SCHEMA IS CARRIED, BECAUSE NO NEXT-1 UNIT HAS EVER RUN** | **That the schema rejects a record with the pin **removed** **and** one with a **null** pin, **and that the verifier proves both rejections** |
| **T4** | **MAJOR** | **I1 — THE EXECUTION PATH WAS NOT WIRED TO THE PIN.** The pin was available in the library and not enforced in the execution | **`prototypes/sir_next1_runner.py`: **THE PINS ARE READ FROM THE MANIFEST; THE PINNED WORKTREES ARE CREATED OR VERIFIED; THE PREVIOUSLY IMPORTED MODULES ARE PURGED; **THE PINNED ROOTS ARE PASSED TO BOTH PARAMETERISABLE FROZEN LOADERS AT THE CALL SITE**; THE LOADED MODULES ARE VERIFIED BEFORE THE FIRST DISPATCH; **AND IT FAILS CLOSED ON A LIVE PATH, A SHADOW MODULE OR A MISMATCHED FILE. **NO FROZEN SiR-ICE BOUND FILE IS EDITED** | **That the runner does all six things; **that a live-tree substitution prevents the unit and writes no ledger anchor; **and that the SiR-ICE 48 bound files are untouched** |
| **T5** | **MAJOR** | **I2 — THE LEDGER ANCHOR WAS NOT WIRED AT CREATION.** The identity record's own digest detects an edit that was not accompanied by a recomputation, **not a coordinated rewrite** | **`prototypes/sir_next1_run_ledger.py`: **EACH UNIT's IDENTITY-RECORD DIGEST AND RECEIPT DIGEST ARE APPENDED TO THE **HASH-CHAINED** LEDGER **BEFORE** THE ARTEFACT IS FINALISED. **THE CHAIN IS **NOT REIMPLEMENTED** — **THE SiR-ICE CAMPAIGN's OWN LEDGER MACHINERY IS IMPORTED AND REUSED** | **That the anchor is written **before** the finalisation; **and that a coordinated rewrite — the artefact edited, the receipt digest recomputed, the identity record rewritten, its own digest recomputed — passes the internal check and is **caught by the external anchor** |
| **T6** | **REQUIREMENT** | **D3's AND D5's ACCEPTANCE CRITERIA WERE QUALITATIVE** — "shows no predictive structure" named no table, no test and no tolerance | **BOTH ARE NOW EXACT, DETERMINISTIC, PRE-EXECUTION RE-COMPUTATIONS: **THE CONTINGENCY TABLE, THE EXACT INDEPENDENCE CONDITION OR STATISTIC, THE PERMITTED DEVIATION (ZERO), THE GENERATION OR DERIVATION RULES, AND A FAIL-CLOSED BEHAVIOUR THAT PREVENTS THE DISPATCH. **NO NUMERICAL THRESHOLD HAS BEEN INVENTED: **THE ZERO DEVIATION IS THE CONSEQUENCE OF A CONSTRUCTION** | **That the criteria are exact and pre-execution; **that the zero deviation is justified by the construction rather than chosen; **and that **the remaining choice — D3's mapping construction and D5's derivation — is left to the owner or the reviewer** |

**AND TWO DEFECTS THAT THE **GENUINE** FIXTURE FOUND IN THE EXISTING MECHANISM,
WHICH THE SYNTHETIC TEST HAD NEVER EXERCISED, **AND WHICH WERE NOT IN THE
REVIEW's LIST:**

* **AN EMPTY PINNED FILE WAS REPORTED AS ABSENT FROM THE PINNED COMMIT**, BECAUSE
THE EXISTENCE CHECK TESTED THE BLOB's EMPTINESS RATHER THAN GIT's EXIT CODE.
**NO BOUND FILE IN THE REAL SUBSTRATES IS EMPTY, SO IT NEVER FIRED.**
* **THE PINNED WORKTREE's "CLEAN" CHECK INCLUDED UNTRACKED FILES**, SO **THE
WORKTREE IS DIRTY THE MOMENT PYTHON WRITES `__pycache__` INTO IT** — **WHICH
WOULD HAVE REFUSED THE SECOND UNIT OF EVERY RUN. **THE CHECK NOW COVERS **THE
TRACKED CONTENT**, AND **THE UNTRACKED CASE IS NOT LEFT UNCOVERED: EVERY
LOADED MODULE IS STILL VERIFIED AGAINST ITS OWN BLOB AT THE PINNED COMMIT.**

**THE REVIEWER'S VERDICT ON THIS EDITION IS A VERDICT ON **THIS** EDITION.**
**THE TECHNICAL REVIEW's VERDICT WAS ON THE PREVIOUS ONE, AND **IT CANNOT BE
REUSED.** **NO EXECUTION IS AUTHORISED BY ANYTHING IN THIS DOCUMENT.**

---

## 3a. The second cold review's findings — and what they revealed

**A SECOND COLD REVIEWER REVIEWED THE PRESERVED PACKAGE (digest `18d787ff…`,
commit `c211003`) AND ALSO RETURNED IT FOR REVISION. **ITS VERDICT IS **RETURN
FOR REVISION**, AND IT IS A VERDICT ON THE CORRECTED PACKAGE — **SO THE
PRESERVED PACKAGE IS NOT APPROVED EITHER.**

**IT CONFIRMED THE FIXES THAT HELD: **THE SCHEMA/VERIFIER DEFECT IS GENUINELY
FIXED (A REAL PRODUCED RECORD VALIDATES; THE VERIFIER RUNS A REAL SCHEMA
VALIDATION). **THE CHECKLIST DEFECT IS GENUINELY FIXED. **THE PURGE, THE
DIRTY-WORKTREE REFUSAL, THE CONTEXT MANAGERS, THE MANDATORY PIN, THE AUDIT
ARITHMETIC AND THE 120/120 RESTART CLAIM ALL HOLD.**

**IT FOUND FOUR MAJORs AND SEVEN MINORs, AND TWO OF THE MAJORs WERE FINDINGS
AGAINST THE BUILDER's OWN FIX CLAIMS:**

| # | Severity | Finding | What was done |
|---|---|---|---|
| **F1** | MAJOR | **THE BOUND PACKET NAMED THE WRONG PROTOCOL DIGEST** — THE REVIEWER's OWN PACKET QUOTED A DIGEST THAT WAS NO LONGER THE PROTOCOL's | **NO LIVE DIGEST IS QUOTED IN A BOUND DOCUMENT AGAIN**; BOTH PLACES POINT AT THE MANIFEST AND AT THE CHECK THAT **RECOMPUTES** IT |
| **F2** | MAJOR | **THE THIRTEEN-CELL-CONDITION FIX WAS INCOMPLETE** — "TEN" AND THE 30-SUMMING FORMULA SURVIVED IN THREE PLACES IN THE PROTOCOL AND TWO IN THE PACKET, **AND NO CHECK COMPARED THE DOCUMENTS' COUNTS** | **ALL FIVE RESIDUALS CORRECTED, PLUS TWO IN THE REVIEW REPORT ITSELF; **AND THE VERIFIER NOW **CROSS-CHECKS THE PROTOCOL, THE PACKET, THE CHECKLIST AND THE REPORT AGAINST EACH OTHER**, SO A SUPERSEDED COUNT OR A 30-SUMMING FORMULA FAILS THE PACKAGE** |
| **F3** | MAJOR | **THE CENTRAL D8 CLAIM WAS NOT IMPLEMENTED** — THE VERIFICATION ITERATED ONLY THE ENUMERATED LIST, AND THE REVIEWER DEMONSTRATED A BYPASS: PIN A PACKAGE LISTING ONLY ITS TOP MODULE AND ITS `__init__.py`, IMPORT A SUBMODULE, EDIT IT IN PLACE, AND THE VERIFICATION PASSED | **THE VERIFICATION NOW COLLECTS EVERY MODULE IN `sys.modules` WHOSE FILE LIES INSIDE THE PINNED ROOT, **FAILS CLOSED** IF ANY MODULE UNDER A PINNED PACKAGE NAME CAME FROM **OUTSIDE** IT, AND COMPARES **EACH** LOADED FILE WITH **ITS OWN BLOB**. **THE BYPASS IS NOW A REGRESSION TEST** |
| **F4** | MAJOR | **THE MANIFEST OMITTED D9 ENTIRELY** | **D9 IS NOW IN THE MANIFEST, AND THE VERIFIER **FAILS IF ANY OF D1–D9 IS MISSING** FROM EITHER THE MANIFEST OR THE PROTOCOL** |
| **F5–F10** | MINOR | **THE ENVELOPE SCHEMA STILL REQUIRED `the_restart` (THE FIRST FIX DID NOT LAND — IT IS REQUIRED INSIDE `the_unit_identity`); THE COST ESTIMATE SAID "D1 IS OPEN"; THE PACKET CLAIMED 51 TESTS AGAINST A REAL 52; THE D9 RECORD OVERSTATED "NO DEVICE-SELECTION PATH" — THE ALS's REPOSITORY **DOES** CONTAIN DEVICE-SELECTION CODE; THE PROTOCOL DID NOT NAME E2's THREE ENDPOINTS; THREE CLAIMED-FIXED D8 BEHAVIOURS HAD NO TESTS** | **ALL FIXED. `the_restart` IS NOW OPTIONAL AND **CONSTRAINED TO 0**; THE COST BOUNDARY IS CORRECTED; THE TEST COUNT IS READ FROM THE CHECK RATHER THAN TYPED; THE D9 CLAIM IS REWORDED TO WHAT IS TRUE — **NO GPU ALS PATH HAS BEEN BUILT OR EXECUTED**; THE THREE ENDPOINTS ARE NAMED; AND THE PURGE, THE DIRTY-WORKTREE REFUSAL, THE CONTEXT MANAGERS AND THE F3 BYPASS ARE ALL EXERCISED** |
| **F11–F14** | OBSERVATION | **PIN ENFORCEMENT IS RESOLVER-LEVEL, NOT SCHEMA-LEVEL; THE BUILDER's PIN BLOCK MIXED DIGEST FORMS; THE PIN IS OPT-IN BY DEFAULT; THE HEADING NUMBERING COLLIDES AND THE VERIFIER CHECKED ONLY D1–D7** | **THE BUILDER's PIN NOW RECORDS **BLOB** DIGESTS; THE HEADING IS RENUMBERED; THE VERIFIER CHECKS D1–D9 AND **CROSS-CHECKS THE DOCUMENTS' COUNTS**; THE REMAINING ITEMS ARE DOCUMENTED AS KNOWN RESIDUALS — **THE PIN's DEFAULT IS STILL THE LIVE TREE, WHICH IS WHY D8 REMAINS OPEN AND WHY THE EXECUTION-PATH WIRING IS AN IMPLEMENTATION DELIVERABLE REQUIRED BEFORE EXECUTION** |

**THE MOST IMPORTANT FINDING IN BOTH REVIEWS IS NOT A DEFECT IN THE PACKAGE:
IT IS THAT **THE BUILDER's OWN RESPONSE MATRIX OVERSTATED TWO FIXES**, AND THAT
**NO CHECK COMPARED THE DOCUMENTS AGAINST EACH OTHER**, SO A STALE COUNT COULD
SURVIVE A REVIEW THAT WAS LOOKING FOR EXACTLY IT. **THE FIX FOR THAT IS NOT A
BETTER CLAIM; IT IS A CHECK, AND THE CHECK IS NOW THERE.**

---

**THE MINOR FINDINGS OF THE FIRST REVIEW WERE ALSO FIXED: E2's TOLERANCE (now D9, §4 below), THE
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

- **The tag (the preserved package):** `next1-prereg-18d787ff`
- **The tagged commit:** `c211003cceecb061554e88c87d814024a5376474`
- **The digest the tag must produce:** `18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad` — **VERIFIED AT THE TIME OF WRITING**
- **The tag (the submitted package):** `next1-prereg-submitted`
- **The submitted digest:** `350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33` — **VERIFIED AT THE TIME OF WRITING**

**THE VERIFICATION COMMANDS:**

```
git -C "C:/Users/user/SIR program" rev-parse next1-prereg-18d787ff^{commit}
git -C "C:/Users/user/SIR program" show next1-prereg-18d787ff:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
git -C "C:/Users/user/SIR program" show next1-prereg-submitted:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
```

**THE FIRST MUST PRINT `c211003cceecb061554e88c87d814024a5376474`, THE SECOND
MUST PRINT `18d787ff…`, AND THE THIRD MUST PRINT THE SUBMITTED DIGEST
`350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33`. IF ANY OF
THEM DOES NOT, THE PACKAGE HAS MOVED AND THIS REVIEW DOES NOT APPLY.**

---

## 8. The one-line summary

**THE CORRECTED PACKAGE IS PRESERVED, ITS ONE UNCLOSABLE DECISION IS DOCUMENTED
WITH ITS SOURCE AND ITS BASIS RATHER THAN PAPERED OVER, AND IT IS SUBMITTED
FOR INDEPENDENT HUMAN REVIEW. NO EXECUTION.**
