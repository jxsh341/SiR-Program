# SiR Programme Status — 2026-12-11

**Authoritative scientific baseline:** `82bf570` (SiR-ICE consolidated interpretation, Branch 5 Level 2 evidence-gap assessment, shared derived metrics, independent verifier). **Audit reconciliation:** `636f35d`. **NEXT-1 preregistration package:** this document's companion artefacts, listed in §4.

**Position: SiR is at Level 1 — Experimental Integration. No Branch 5 / Level 2 requirement is satisfied.**

---

## 1. What is established

| Component | Status |
|---|---|
| **SiR-ICE experimental scope** | **240/240 closed**; G10 exhausted and refusing |
| **Valid evidence** | **240 units** = 96 primary + 120 unaffected controls + 24 corrected controls; the original 24 defective units are quarantined and excluded, not erased |
| **Ledger** | **127 entries, chain intact**; the first 100 entries' bytes provably the prefix of the final file |
| **Register** | unchanged since the D9 reconciliation; 48/48 bound files verify; package digest `c3aef3b8…` |
| **Root cause of the break** | **THE SiR REPO's OWN UNPINNED COUPLING**: `scripts/m1_repeatability.py` INSERTS THE LIVE EXTERNAL REPOSITORY INTO `sys.path` AT IMPORT TIME, AND **41 SUCH HARD-CODED EXTERNAL-PATH REFERENCES EXIST ACROSS THE REPOSITORY** - **SO THE SiR CODE IS BOUND TO A MOVING EXTERNAL HEAD WITH NO VERSION PINNING** |
| **Repository-pair consistency** | **THE LIVE ICARUS TREE HAS ADVANCED PAST THE PINNED COMMIT AND IS **NO LONGER COMPATIBLE** WITH THE SiR REPO's M1 CODE: EIGHT TEST MODULES NO LONGER COLLECT AND THIRTEEN FURTHER SUBSTRATE TESTS FAIL AGAINST IT. **THE FROZEN EVIDENCE IS UNAFFECTED (the pinned commit reproduces every bound digest and every artefact), BUT **NO EXPERIMENT MAY RUN AGAINST THE LIVE SUBSTRATE TREE** - **SEE GATE ITEM 9 AND DECISION D8.** |
| **External substrate bindings** | **exactly reproducible** at the pinned commits — but **in two different forms**: ALS by **blob bytes**, Icarus by **CRLF checkout bytes**. **The live Icarus tree has advanced to the ICARUS-ARC programme, so its live files no longer match the frozen bindings.** The binding form for NEXT-1 is decision **D8** |
| **Authorization** | exhausted; the package carries **no execution authority** |
| **Consolidated reporting** | two authoritative reports on one shared, independently verified numerical source (`scripts/sir_ice_verify_consolidated_reports.py`: PASS) |
| **Leadger reconciliation test** | fixed in isolation (`0484786`), with a mutation proof that the new assertion catches a write |
| **Suite** | **7 pre-existing failures** before the external substrate advanced; **21 modules are now affected** (8 collection errors + 13 substrate-test failures) **by the Icarus repository's move past the pinned commit** - **not by any SiR-ICE or NEXT-1 work** |

## 2. What the science says, at its true strength

| Result | Value | Qualification that must travel with it |
|---|---|---|
| Interaction `I` (L1 basis) | **+0.2899**, 95% CI [+0.1632, +0.4149] | exact Wilcoxon and sign-test p **0.015625**; **Holm-adjusted p 0.078125 — not family-wise significant** |
| Seeds above the exact test baseline | **C0/C1/C2/C3 = 2/0/2/5 of 12**, required **10/12** | **no cell meets the capability requirement** |
| Learning-state changes | ALS **24/24** wherever enabled; Icarus **24/24** wherever enabled | behavioural learning is seed-variable: C3 mean L1 **+0.1337**, **8/24** passing |
| Retention | corrected R3 gap **+0.1337**, **8/24**; R1/R2 **96/96** | learned-weight retention across a **300 ms process-boundary** interruption; **R1 is storage and is never evidence of memory** |
| Alignment probe | **+0.3750** (p 0.0078125); ideal-drive null | the alignment prediction holds; the mechanism is **not** established |
| Adaptation | C3 mean A1 **−0.4167**, 0/24; A5 erasure contrast 0.0000 | **not demonstrated** |
| Content attribution | **unresolved** | the `shuffled_response` arm left **MN9_L** intact and **outperformed C3 by +0.2500**; the `random_channel` receipt recorded **pre-replacement** rates |

## 3. What remains unknown

1. **Whether the substrate's learned state causes the measured behavioural effect** once the information pathway is genuinely ablated, the cue-identity shortcut is removed, and the ALS's drive cannot act as a label proxy. **This is NEXT-1's question.**
2. **Whether the current live substrate tree could reproduce any SiR-ICE result.** **It cannot: the Icarus repository has advanced past the pinned commit, and against the live tree the receipts, the fingerprints, the channel behaviour and the pass-through measurements all differ.** The pinned commit does reproduce the frozen evidence.
3. **Which backend any of the 240 SiR-ICE units ran.** The artefacts record none; the compiled path is proven bitwise identical, so the science is unaffected, but **the campaign-wide acceleration benefit is not demonstrable from the evidence**.
4. Whether any Level 2 requirement can be met: general reasoning, general/episodic memory beyond the journal, replicated acquisition beyond the characterised configuration, real-substrate A–E outside the bounded regimes, integrated evidence beyond GridFetch/GNG521, a validated trust policy, and full mid-episode state recovery.
5. Whether **any** external party has reproduced any SiR result. **It has not**; the verifiers are independent in code but in-repo.

## 4. The three workstreams, and where each stands

| Workstream | Objective | Status | Next action |
|---|---|---|---|
| **Scope (D1)** | **DECIDED BY THE OWNER 2026-12-11: **336 UNITS** (312 IN THE MAIN MATRIX + A 24-UNIT STRATIFIED REPRODUCIBILITY AUDIT), ON THE MEASURED EVIDENCE THAT ALL 120 HISTORICAL RESTART PAIRS ARE BIT-IDENTICAL ON EVERY ENDPOINT AND ON THE RECEIPTS. THE COST FALLS FROM 2359.6 TO **1274.1** REFERENCE HOST-HOURS (503.8 h ON THE COMPILED SINGLE-WORKER MODEL), AFTER THE COLD REVIEW'S ARITHMETIC FINDING CORRECTED THE AUDIT's CHARGED SIZE FROM 30 UNITS TO THE 24 THE DESIGN DECLARES. NO CONDITION, ARM, REQUIREMENT OR CRITERION IS REMOVED. **THE OWNER's CONDITION IS BINDING: THE AUDIT IS A GENUINE INTEGRITY GATE - A MISMATCH
TRIGGERS AN INCIDENT, SUSPENDS THE AFFECTED EXECUTION, AND IS NEVER ABSORBED INTO
STATISTICAL VARIATION. THE DESIGN IS **13 CELL-CONDITIONS** (4 INTACT CELLS + 8
C3 ARMS + 1 C1 FLOOR), AND THE AUDIT'S ALLOCATION NOW ADDS UP TO **EXACTLY 24
UNITS**: ONE PER CELL-CONDITION (13) + TWO EXTRA FOR EACH OF THE FOUR
ATTRIBUTION-CRITICAL ARMS (8) + TWO EXTRA FOR THE C3 INTACT CELL (2) + ONE EXTRA
FOR THE C1 FLOOR (1)** | **NONE - D1 IS DECIDED** |
| **Pinned-worktree failures** | **CLASSIFIED PER TEST, NOT AS ONE STABLE SET: **7 PRE-EXISTING** (THE BASELINE IS THE SESSION's OWN CLEAN-TREE RECORD), **1 NEWLY COLLECTIBLE** (THE M1 REPEATABILITY MODULE, WHICH COULD NOT COLLECT BEFORE, AND WHICH READS A SPEC FILE THE ICARUS REPOSITORY HAS MOVED), **4 THAT INTENTIONALLY INSPECT THE LIVE TREE** (ONE OF WHICH PASSES IN ISOLATION), AND **1 CROSS-PROCESS FLAKE** (THE SLIC-S4 PROMOTION DIGEST). **THREE PINNED RUNS RECONCILE EXACTLY: **11 STABLE FAILURES PLUS UP TO TWO UNSTABLE MEMBERS** - A TREE-STATE ARTEFACT OF THE REVIEW ITSELF, AND A LIVE-STATE ASSERTION ABOUT THE EXTERNAL REPOSITORIES, WHICH THE ICARUS-ARC PROGRAMME WAS ACTIVELY WORKING IN (ITS HEAD ADVANCED FROM `01ec2c4` TO `62dffad` DURING THIS REVIEW) - **WHICH IS WHY TWO RUNS REPORTED 13 AND THE THIRD REPORTS 11**. **THE CLASSIFICATION FIXED A MASKED FAILURE: `scripts/v6_executor.py` ALSO REACHED INTO THE LIVE TREE, SO TWO PRE-EXISTING FAILURES WERE FAILING WITH AN ImportError INSTEAD OF THEIR OWN ASSERTION - IT IS NOW PARAMETERISED, AND BOTH FAIL WITH THEIR ORIGINAL REASON** |
| **E2 tolerance (D9)** | **THE SOURCE IS LOCATED AND THE MEASUREMENT BASIS IS ESTABLISHED: `docs/sir_acceleration_tool/SIR_ACCELERATION_TOOL_REQUIREMENTS.md` §5, `### E2 — BEHAVIOURAL: the ALS's optimiser`, LINES 472–481, PLUS **R2** — **THREE NAMED ENDPOINTS (PROBE ACCURACY, THE CHANNEL's DELIVERED RATE, THE BEHAVIOURAL ADAPTATION), THE PARAMETER HASH RECORDED PER PATH, THE THREE-CLASS MISMATCH CLASSIFICATION, THE PAIRED FORM, AND THE RULE THAT THE TOLERANCE IS DECLARED BEFORE THE COMPARISON.** **THE FULL RECORD IS `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md`.** **THE NUMBER IS NOT IN THE SOURCE AND CANNOT BE DERIVED FROM THE PROGRAMME's ARTEFACTS: **E2 COMPARES THE ALS's GPU PATH AGAINST ITS CPU PATH, AND THERE IS NO GPU ALS PATH, SO THERE IS NO MEASURED DIVERGENCE DISTRIBUTION.** **THE TWO OPERATIVE ALS TOLERANCES THAT EXIST (`atol=1e-6`, `atol=1e-5`) ARE RECORDED AS CANDIDATE ANCHORS, NOT A SELECTION, AND THE AGENT HAS NOT SELECTED A VALUE.** **AND NO NEXT-1 UNIT EXERCISES E2 ON THE CURRENT DESIGN - E1 IS THE CONTRACT ON THE CRITICAL PATH** | **THE OWNER's OR THE INDEPENDENT REVIEWER's DECLARATION, ON THE ESTABLISHED BASIS, BEFORE ANY E2 COMPARISON** |
| **Pinning (D8)** | **IMPLEMENTED AND VERIFIED: THE MANIFEST PINS BOTH SUBSTRATES BY COMMIT AND PER-FILE BLOB DIGEST, THE PIN GUARD PURGES ANY CACHED SUBSTRATE MODULES AND CHECKS BOTH THE LOADED MODULE's PATH AND ITS DIGEST, A MISMATCH FAILS THE UNIT CLOSED, AND THE EIGHT AFFECTED MODULES COLLECT AGAINST THE PINNED WORKTREE. THE FROZEN BOUND FILES ARE **NOT EDITED** - THE PIN IS PASSED TO THE ALREADY-PARAMETERISABLE LOADERS AT THE CALL SITE. **THE OWNER SUPPORTS THE APPROACH AND THE CALL-SITE IMPLEMENTATION, BUT A MECHANICALLY IMPLEMENTED D8 IS NOT AN INDEPENDENTLY APPROVED D8** | **INDEPENDENT APPROVAL - THE DECISION REMAINS OPEN** |
| **Reviewer packet** | **ASSEMBLED AND VERIFIABLE: `docs/SIR_NEXT1_REVIEWER_HANDOVER.md` CARRIES THE SIX REQUIRED ITEMS - THE EXACT PROTOCOL DIGEST `a4a91d14…`, THE 336-UNIT DESIGN AND THE AUDIT-GATE REQUIREMENTS, THE COMPLETE D8 IMPLEMENTATION AND ITS 51 INTEGRITY TESTS, ALL THREE PINNED-SUITE MEASUREMENTS WITH THE PER-TEST CLASSIFICATION, THE CROSS-PROCESS INSTABILITY EVIDENCE, AND THE PINNED-INTEGRITY vs LIVE-CLEANLINESS DISTINCTION. `scripts/sir_next1_reviewer_handover_check.py` REGENERATES EVERY NUMBER IN IT FROM THE REPOSITORY ALONE** | **THE REVIEW BY SOMEONE WHO DID NOT BUILD THE PACKAGE** |
| **Submission** | The corrected package, submitted for independent human review | **THE CORRECTED PACKAGE IS PRESERVED AS AN IMMUTABLE GIT TAG AND SUBMITTED: `docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md` NAMES THE EXACT IDENTITY TO REVIEW, THE FOUR CORRECTIONS TO VERIFY FIRST, THE D9 RECORD, AND THE TAG.** **A FRESH COLD REVIEW OF THE CORRECTED PACKAGE IS ALSO IN FLIGHT AS AN INTERIM CHECK - AND IT IS A SECOND PAIR OF EYES, NOT AN INDEPENDENT REVIEW** | **THE HUMAN REVIEWER's VERDICT** |
| **Scientific review** | Independent review of the NEXT-1 package | **A COLD REVIEWER WITH NO PRIOR CONTEXT ON THE BUILD **RETURNED THE PACKAGE FOR REVISION**, FINDING **FOUR MAJOR** DEFECTS: THE "TEN CELL-CONDITIONS" COUNT AGAINST A MATRIX OF THIRTEEN (WITH AN AUDIT ALLOCATION THAT ADDED UP TO THIRTY WHILE THE PACKAGE REPORTED TWENTY-FOUR), EVERY D8-BEARING IDENTITY RECORD VIOLATING THE BOUND SCHEMA WHILE THE VERIFIER ONLY CHECKED KEY PRESENCE, THE D8 PIN BEING ONLY PARTIALLY ENFORCED (A DEMONSTRATED PURGE BUG, AN UNENUMERATED-FILE GAP, A DIRTY-WORKTREE REUSE GAP, CONTEXT MANAGERS THAT CLAIMED A VERIFICATION THEY DID NOT PERFORM, AND AN OPTIONAL PIN), AND THE BOUND CHECKLIST STILL REVIEWING THE SUPERSEDED DESIGN. **EVERY FINDING WAS VERIFIED INDEPENDENTLY AND FIXED**, AND THE RESPONSE MATRIX IS IN THE REVIEW REPORT. **THE REVIEW ALSO CONFIRMED THE PACKAGE's SPINE - THE DIGEST, THE UNIT ARITHMETIC, THE COST MODEL, THE POWER ANALYSIS, THE 120/120 RESTART CLAIM, THE AUDIT'S FAIL-CLOSED WORDING, THE TWO EQUIVALENCE CONTRACTS, AND THE ABSENCE OF ANY FORBIDDEN CLAIM - AND FOUND NO BLOCKER ON THE SCIENTIFIC QUESTION** | **A REVIEW BY SOMEONE WHO IS NEITHER THE BUILDER NOR A SUBAGENT OF IT** - A COLD PASS BY THE SAME MODEL IS A SECOND PAIR OF EYES, NOT AN INDEPENDENT REVIEW |
| **Technical review (2026-12-12)** | **A SOURCE-LEVEL TECHNICAL REVIEW OF THE SUBMITTED PACKAGE (`350c40fe…`) RETURNED IT FOR REVISION WITH **THREE CRITICAL DEFECTS AND TWO MAJOR IMPLEMENTATION REQUIREMENTS**: **THE FABRICATED PIN-VERDICT BYPASS** (THE IDENTITY RESOLVER ACCEPTED A CALLER-ASSERTED `PINNED` VERDICT, AND THE PACKAGE's OWN SUCCESSFUL TEST SUPPLIED A SYNTHETIC PIN AND A FABRICATED VERDICT, WHICH PROVED NOTHING); **THE VERIFICATION RUNNING AFTER THE EXPERIMENT** (THE PIN CONTEXT MANAGERS VERIFIED IN THEIR `finally` BLOCKS, SO A FAILURE COULD NOT PREVENT THE DISPATCH); **A SCHEMA THAT PERMITTED A NULL PIN**; **I1's EXECUTION-PATH PIN WIRING**; **AND I2's LEDGER ANCHORING AT CREATION.** **THE CORRECTIONS ARE IMPLEMENTED AND TESTED, D3's AND D5's CRITERIA ARE NOW OPERATIONAL, D1's WORDING ABOUT WHAT THE AUDIT DOES AND DOES NOT ESTABLISH IS CORRECTED, **AND THE PACKAGE HAS **A NEW IDENTITY** — **THE TWO PRESERVED TAGS ARE UNCHANGED** | **A **FRESH** REVIEW OF THE REVISED PACKAGE: **THE REVIEW THAT PRODUCED THESE FINDINGS **CANNOT** BE THE REVIEW OF THE CORRECTED PACKAGE** |
| **Scientific** | Design and execute NEXT-1 | **Preregistration complete; awaiting independent review.** Specification, protocol, F1–F7 with acceptance criteria, the F7 instrumentation (implemented and tested), the evidence schemas, the power analysis, the review checklist, and the package manifest all exist | Independent review (§14.2 of the preregistration), then the owner's decisions on **D1–D8** |
| **Engineering** | Preserve and extend the acceleration infrastructure | Evidence consolidated in `docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md`, with its six explicit non-proofs and the superseded figures that must not be cited | Preserve; **re-run the full-length combined-tree equivalence proof against the NEXT-1 instrument before any NEXT-1 unit runs** |
| **Commercial** | Prepare the fundraising case | Evidence base with every defensible claim sourced, every prohibited claim with its reason, and the stale external artefacts flagged | **Two documents in `Downloads/` still need the owner's correction** — the website overview's "all six categories" claim and the investment case's stale execution state. **They are the owner's artefacts and were not altered** |

## 5. What is required before NEXT-1 can execute

1. **Independent review** of the preregistration and the instrumentation design, by someone other than the author, with the findings recorded in the package manifest.
2. **The owner's decisions on D1–D8**, in particular **D1 (the 624-unit scope and its cost)**, **D2 (the control-compliance CI bound)** and **D8 (how the substrate is pinned, and that the execution runs from a worktree at the pinned commit)**.
3. **The instrument implementation** of F1–F7 — six of the seven touch bound files, so **the package must be rebuilt, reviewed and granted**.
4. **The combined-tree full-length equivalence re-proof** against the corrected instrument.
4. **A separate execution authorization** naming the package digest, the protocol digest and the unit count, with the scope ceiling recomputed. **The exhausted SiR-ICE scope is not reopened by the preregistration.**
5. **A substrate pinning decision (D8).** NEXT-1's package must bind the substrate in a **reconstructible, platform-independent** form — the pinned commit, the per-file blob digests at that commit, the line-ending policy and a reconstruction proof — because the closed package's binding form is reproducible only by a checkout under the recorded policy, and the Icarus repository has moved on.

**None of these is satisfied by the preregistration's existence, by its approval, or by the completion of the instrumentation.**

## 6. The register entry

**The NEXT-1 charter decision is prepared but not applied**, because the register is one of the 48 bound files and a bound-file change is a STOP until the package is rebuilt, independently reviewed and granted. **The recommendation is to fold the entry into the NEXT-1 package rebuild** (decision **D7**).

## 7. The records that govern this programme

| Record | Purpose |
|---|---|
| `docs/SIR_DECISIONS_REGISTER.md` | the running decision record; **D9** carries the SiR-ICE closure |
| `docs/SIR_ICE_CONSOLIDATED_SCIENTIFIC_INTERPRETATION_2026-12-10.md` | the authoritative interpretation of the experiment |
| `docs/SIR_BRANCH5_LEVEL2_EVIDENCE_GAP_ASSESSMENT_2026-12-10.md` | the authoritative programme-gap assessment and the experiment sequence |
| `docs/SIR_THREE_WORKSTREAM_CHARTER_2026-12-10.md` | the workstream separation and the non-interference rules |
| `docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md` | **the authoritative NEXT-1 protocol** |
| `docs/SIR_NEXT1_PROTOCOL_SPECIFICATION_2026-12-10.md` | the retained design record the protocol was built from |
| `docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md` | the reviewer's checklist |
| `docs/sir_acceleration_tool/SIR_ACCELERATION_ENGINEERING_EVIDENCE_2026-12-10.md` | the engineering evidence, kept separate from the science |
| `docs/SIR_FUNDRAISING_EVIDENCE_BASE_2026-12-10.md` | the commercial evidence base, kept separate from both |
| `results/sir_ice_analysis/SIR_ICE_CONSOLIDATED_DERIVED_METRICS.json` | the single numerical source both reports derive from |
| `authorization/ungranted/sir_next1_preregistration_manifest.json` | the NEXT-1 package manifest — **under `ungranted/`, because it carries no execution authority** |
