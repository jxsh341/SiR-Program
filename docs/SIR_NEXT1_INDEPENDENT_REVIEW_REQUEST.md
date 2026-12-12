# NEXT-1 — Request for Independent Human Review (and decision closure)

> **THIS DOCUMENT IS **NOT** A BOUND INPUT OF THE PACKAGE UNDER REVIEW, AND IT
> IS DELIBERATELY SO: **THE REVIEW TARGET MUST NOT MOVE, AND A DOCUMENT THAT
> THE REVIEWER READS BUT THE PACKAGE DOES NOT BIND IS THE ONLY WAY TO ADD AN
> INSTRUMENT WITHOUT MOVING THE ARTEFACT.** **THE REVIEW TARGET REMAINS THE
> TAG `next1-prereg-submitted-r2`.**

**THE REVIEW MUST BE PERFORMED BY A HUMAN WHO NEITHER BUILT THE PACKAGE NOR
PARTICIPATED AS A SUBAGENT.** **TWO COLD AGENT REVIEWS HAVE ALREADY FOUND
FOUR MAJOR DEFECTS THAT THE PACKAGE's OWN VERIFIER PASSED CLEANLY, WHICH IS
THE EVIDENCE THAT AN AGENT — HOWEVER COLD — IS NOT AN INDEPENDENT REVIEWER.**

---

## 1. The exact artefact under review

| | |
|---|---|
| **The protocol digest** | **`e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`** |
| **The immutable tag** | **`next1-prereg-submitted-r2`** |
| **The commit** | **`603bb09db186506cef8bafc4a3ee36824cccb1d4`** |
| **The preserved earlier identity** | tag `next1-prereg-18d787ff`, commit `c211003`, digest `18d787ff…` — **PRESERVED, NOT REPLACED** |
| **The manifest** | `authorization/ungranted/sir_next1_preregistration_manifest.json` — **UNDER `ungranted/`: IT AUTHORIZES NOTHING** |
| **The reviewer's packet** | `docs/SIR_NEXT1_REVIEWER_HANDOVER.md` |
| **The checklist** | `docs/SIR_NEXT1_INDEPENDENT_REVIEW_CHECKLIST.md` |
| **The D9 source record** | `docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md` |
| **The review submission** | `docs/SIR_NEXT1_REVIEW_SUBMISSION_2026-12-12.md` |

### 1.1 The identity check — run this FIRST, and do not proceed if it fails

```bash
cd "C:/Users/user/SIR program"
git rev-parse next1-prereg-submitted-r2^{commit}
git show next1-prereg-submitted-r2:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
git show next1-prereg-18d787ff:docs/SIR_NEXT1_EXPERIMENTAL_PREREGISTRATION.md | sha256sum
```

**THE FIRST MUST PRINT `603bb09db186506cef8bafc4a3ee36824cccb1d4`; THE SECOND MUST
PRINT `e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`; THE
THIRD MUST PRINT `18d787ff6682f1704b74d86faad5bd67f0071de37ecd3c3a5ea40c77d43310ad`.**
**IF ANY OF THEM DOES NOT, THE PACKAGE HAS MOVED AND THIS REVIEW DOES NOT APPLY.**

---

## 2. A WARNING THE REVIEWER MUST READ BEFORE RUNNING THE VERIFIER

**IF YOU CHECK OUT THE TAG INTO A FRESH WORKTREE AND RUN THE VERIFIER THERE, IT
WILL REPORT **28 FAILURES** — **AND NONE OF THEM IS A DEFECT IN THE NEXT-1
PACKAGE.** **THIS IS A KNOWN, MEASURED PROPERTY OF THE PACKAGE's VERIFICATION
INSTRUMENT, AND IT IS ITSELF A FINDING (SEE §6, DEFECT 1).**

| The failure class | The count | The cause — established by measurement |
|---|---|---|
| **"a bound file changed"** for the SiR-ICE closed package | **26** | **THE SiR-ICE BOUND FILES ARE BOUND TO A CHECKOUT-SPECIFIC BYTE FORM.** `git ls-files --eol` reports `i/lf w/crlf attr/text eol=lf` in the main working tree — **THE MAIN TREE'S FILES CARRY CRLF WHILE A FRESH CHECKOUT MATERIALISES LF FROM THE SAME BLOB.** `src/integration/als_real.py` is `97dedfe5…` in the main tree and `b15b3710…` in a fresh worktree: **THE SAME COMMIT, THE SAME BLOB, TWO DIFFERENT BYTE FORMS** |
| **"a bound input changed since the manifest was built: scripts/m1_repeatability.py"** | **1** | **THE SAME LINE-ENDING PHENOMENON**, for one of the NEXT-1 package's own 20 bound inputs. **THE BLOB FORM MATCHES 20 OF 20**; **ONLY THE WORKING-TREE FORM DIFFERS** |
| **"the SiR-ICE scope root holds 0 units, not 240"** | **1** | **THE 240 HISTORICAL `cell_run.json` ARTEFACTS ARE NOT IN GIT** (240 on disk, 1 tracked path). **NO CHECKOUT CAN CONTAIN THEM** |

**SO THE VERIFICATION MUST BE RUN IN THE MAIN WORKING TREE
(`C:/Users/user/SIR program`), WHERE THE PACKAGE's PASS IS REPRODUCIBLE, WITH
THE TAG AS THE IDENTITY ANCHOR. **THE REVIEWER SHOULD NOTE THIS AS A FINDING
AND SHOULD NOT REPEAT THE PACKAGE's CLAIM THAT "THE VERIFIER PASSES" WITHOUT
QUALIFYING IT.**

**WHAT **IS** CHECKOUT-INDEPENDENT, AND WHICH THE REVIEWER CAN CHECK IN A
FRESH CHECKOUT: **THE PROTOCOL DIGEST ITSELF** (`e4d79d40…` IN BOTH THE MAIN
TREE AND A FRESH WORKTREE), **THE MANIFEST's BLOB BINDINGS (20/20), AND EVERY
NEXT-1-SPECIFIC INSTRUMENT** — THE PIN, THE IDENTITY MODULE, THE SCHEMA AND THE
CROSS-DOCUMENT CHECKS.

### 2.1 The verification to run, in the main working tree

```bash
cd "C:/Users/user/SIR program"
env -u PYTHONPATH -u PYTHONNOUSERSITE \
  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  scripts/sir_next1_verify_preregistration_package.py
env -u PYTHONPATH -u PYTHONNOUSERSITE \
  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  scripts/sir_next1_reviewer_handover_check.py
env -u PYTHONPATH -u PYTHONNOUSERSITE \
  "C:/Users/user/AppData/Local/hermes/hermes-agent/venv/Scripts/python.exe" \
  -m pytest tests/test_sir_next1_execution_identity.py \
             tests/test_sir_next1_substrate_pinning.py \
             tests/test_sir_next1_substrate_compatibility.py -q
```

**THESE THREE TEST FILES EXECUTE NO EXPERIMENT. NO OTHER TEST FILE IS
PERMITTED, AND **NO EXPERIMENT MAY BE RUN AT ALL.**

---

## 3. What the reviewer must assess — D9's scope clarification

**THE OWNER's INSTRUCTION, WHICH THE REVIEWER MUST ANSWER EXPLICITLY, ITEM BY
ITEM. **THE REVIEWER MUST STATE, FOR EACH OF THE FOUR, WHETHER IT IS
**SUPPORTED**, **NOT SUPPORTED**, OR **SUPPORTED ONLY IF <CONDITION>**, AND MUST
GIVE THE EVIDENCE.**

| # | The proposition the reviewer must assess | The reviewer's disposition | The evidence the disposition rests on |
|---|---|---|---|
| **D9-a** | **E2 HAS THREE BEHAVIOURAL ENDPOINTS AND A PARAMETER-HASH RECORD.** The source requirement names them: **the probe accuracy, the channel's delivered rate, the behavioural adaptation** — plus the parameter hash recorded per path, which is **recorded, not tolerated** ("a differing hash is a fact to record, not a defect to hide") | | |
| **D9-b** | **NO GPU ALS PATH HAS BEEN BUILT OR EXECUTED.** The ALS's repository does contain device-selection code, but **no GPU ALS path was ever built or run**; the results document marks ALS acceleration "OUT OF SCOPE" and the engineering evidence records that the GPU backend was withdrawn and "a GPU would make it slower" | | |
| **D9-c** | **THE CURRENT NEXT-1 DESIGN DOES NOT EXERCISE E2.** E2 compares two ALS paths; the programme has one; every NEXT-1 unit runs the ALS on that single path. **E1 IS THE CONTRACT ON THE CRITICAL PATH**, its tolerance is `EXACT`, and **D6's combined-tree re-proof is an E1 re-proof** | | |
| **D9-d** | **D9 MUST BE RESOLVED BEFORE ANY FUTURE D6 SCOPE THAT INCLUDES THE ALS OPTIMISER.** If the re-proof is ever to cover the ALS's optimiser, the tolerance must be declared **before** that re-proof | | |

**AND THE REVIEWER MUST STATE WHETHER THE SCOPING IN **D9-c** IS A CORRECT
DESCRIPTION OF THE PROGRAMME's STATE **OR** A MEASUREMENT IN DISGUISE — **THAT
IS, WHETHER IT IS A WAY OF AVOIDING A DECISION THAT THE DESIGN STILL REQUIRES.**
**THE BUILDER's POSITION IS THAT IT IS THE LATTER-FREE READING, AND THE
REVIEWER MUST TEST THAT POSITION RATHER THAN ACCEPT IT.**

### 3.1 On the tolerance itself — what the reviewer must NOT be asked to do, and what it MUST do

**NO NUMERIC E2 TOLERANCE HAS BEEN SELECTED, AND NONE MAY BE INFERRED FROM THE
PACKAGE AS AN APPROVED VALUE.** **THE TWO OPERATIVE ALS TOLERANCES THAT EXIST IN
THE PROGRAMME ARE RECORDED AS **CANDIDATE ANCHORS**, NOT AS A SELECTION:
`atol=1e-6` (the ALS's embeddings, `tests/test_als_real.py:80`) and `atol=1e-5`
(the ALS's batching-equivalence logits, `tests/test_als_real.py:183`). **NEITHER
IS E2's COMPARISON** — one is an internal consistency check, the other compares
two CPU execution shapes of the same ALS.

**THE REVIEWER MUST:**

1. **ASSESS WHETHER A VALUE SET ON THOSE ANCHORS WOULD BE **SCIENTIFICALLY AND
   TECHNICALLY JUSTIFIED** FOR E2's ACTUAL COMPARISON — **WHICH NONE OF THEM
   IS** — **OR DECLARE THAT NO EXISTING ANCHOR IS ADEQUATE.**
2. **IF IT PROPOSES A VALUE, STATE THE DERIVATION EXPLICITLY, AND SAY WHETHER IT
   COULD BE DERIVED FROM THE PROGRAMME's EVIDENCE AT ALL** (the honest answer is
   **no**: **there is no measured CPU-versus-GPU divergence distribution, because
   no GPU ALS path exists**).
3. **NOT TREAT THE ABSENCE OF A VALUE AS A REASON TO DEFER EVERYTHING: **THE
   SCOPING IN D9-c IS A SEPARATE MATTER AND CAN BE DISPOSED OF NOW.**
4. **RECOMMEND WHAT THE PROTOCOL SHOULD DO IF E2 IS EVER BROUGHT INTO SCOPE** —
   **WHICH, ON THE CURRENT EVIDENCE, MEANS BUILDING AND MEASURING A GPU ALS PATH
   FIRST, RATHER THAN DECLARING A BAND FOR A COMPARISON THAT CANNOT BE RUN.**

---

## 4. The decision disposition table — every decision must receive an explicit disposition

**THE REVIEWER MUST RETURN A DISPOSITION FOR **EACH** DECISION BELOW. **A
DISPOSITION IS ONE OF: **SETTLED**, **OPEN — REMAINING OPEN**, **SETTLED BY
THIS REVIEW (with the value stated)**, OR **NOT SUPPORTED (with the reason)**.
**"NO COMMENT" IS NOT A DISPOSITION.**

| The decision | The question, in the protocol's own words | The status at the submitted identity | **The reviewer's disposition** | **The evidence it rests on** |
|---|---|---|---|---|
| **D1** | **THE UNIT COUNT AND ITS COST** | **SETTLED BY THE OWNER 2026-12-11 AT 336 UNITS**, with the audit-gate condition binding | | |
| **D2** | **THE CONTROL-COMPLIANCE TOLERANCE** — the magnitude criterion's +0.10 is inherited, but the CI upper bound of **+0.25** is new and needs sign-off | **OPEN — reviewer's decision** | | |
| **D3** | **WHETHER THE IDENTITY-DISSOCIATION MAPPING IS REGENERATED PER SEED OR FIXED ACROSS THE RUN** | **OPEN — implementation choice, to be recorded before execution** | | |
| **D4** | **THE PUBLISHED PERMUTATION SEED** for the block order — the method is fixed; the seed value must be published in the manifest before execution | **OPEN — to be fixed at package build** | | |
| **D5** | **THE EXACT DERIVATION OF THE OUTCOME-BLIND DRIVE** (F6): cue-matched and label-blind, with the contingency published as the acceptance test | **OPEN — implementation choice, criterion fixed** | | |
| **D6** | **THE COST OF RE-RUNNING THE FULL-LENGTH COMBINED-TREE EQUIVALENCE PROOF** against the corrected instrument, which the owner must schedule before execution | **OPEN — owner's scheduling decision** | | |
| **D7** | **WHETHER THE NEXT-1 REGISTER ENTRY IS APPLIED NOW** or folded into the NEXT-1 package rebuild | **OPEN — owner's decision** | | |
| **D8** | **HOW THE SUBSTRATE IS PINNED FOR NEXT-1, AND WHERE THE EXECUTION RUNS** | **OPEN — owner's decision. THE MECHANISM IS IMPLEMENTED AND VERIFIED; **THE EXECUTION-PATH WIRING IS NOT** | | |
| **D9** | **THE E2 BEHAVIOURAL TOLERANCE AND THE PER-PATH PARAMETER-HASH COMPARISON PROCEDURE** | **OPEN — the owner's or the independent reviewer's declaration, on the established basis, **BEFORE ANY E2 COMPARISON**; **IF D6's RE-PROOF IS TO COVER THE ALS's OPTIMISER, BEFORE D6** | | |

### 4.1 D8 specifically — the reviewer must answer both questions separately

| The question | The reviewer's answer |
|---|---|
| **IS THE PINNING **MECHANISM** SUFFICIENT?** **THE INDEPENDENT PROBES IN §6 CONFIRM: EVERY MODULE LOADED FROM THE PINNED ROOT IS VERIFIED AGAINST ITS OWN BLOB (THE ENUMERATED LIST IS NOT THE LIMIT), A PINNED-NAME MODULE LOADED FROM OUTSIDE THE ROOT FAILS CLOSED, THE PURGE REMOVES THE DOTTED SUBMODULES, THE PIN IS MANDATORY **AT THE SIGNATURE LEVEL**, AND A DIRTY REUSED WORKTREE IS REFUSED.** **THE REVIEWER MUST CONFIRM THESE FROM THE CODE, NOT FROM THIS TABLE** | |
| **WHAT EXECUTION-PATH WIRING REMAINS OUTSTANDING?** (§5 lists it) **THE REVIEWER MUST STATE WHETHER D8 CAN BE APPROVED **WITH THE WIRING OUTSTANDING AS A PRE-EXECUTION COMMITMENT**, **OR WHETHER IT MUST BE COMPLETE FIRST** | |

---

## 5. The outstanding implementation requirements — not decisions, and not optional

**THESE ARE DELIVERABLES THAT MUST BE COMPLETE AND COMMITTED **BEFORE ANY
EXECUTION**. **THE REVIEWER MUST CONFIRM THE LIST IS COMPLETE AND MUST NOT
TREAT ANY OF THEM AS CLOSED BY THE REVIEW.**

| # | The requirement | The state at the submitted identity |
|---|---|---|
| **I1** | **THE EXECUTION PATH IS WIRED TO THE PIN** — the harness must call the pinned loaders with the pinned root and the pin guard's verification, **so that the pin is enforced in the execution and not only available in the library** | **NOT DONE.** `scripts/m1_repeatability.py` still defaults to the live tree (`os.environ.get("SIR_NEXT1_PINNED_ICARUS_ROOT", r"C:/Users/user/fly-cognition")`) |
| **I2** | **EACH UNIT's IDENTITY RECORD AND RECEIPT DIGESTS ARE APPENDED TO THE HASH-CHAINED RUN LEDGER **AT CREATION**, BEFORE THE ARTEFACT IS FINALISED** — so a coordinated rewrite is detected externally | **NOT DONE** |
| **I3** | **THE HARD-CODED LIVE-PATH INJECTION IN `scripts/m1_repeatability.py` IS REPLACED** (the protocol counts the hard-coded external-path references) | **NOT DONE** — **and this file is also the one bound input whose working-tree digest is checkout-dependent (§6, defect 1)** |
| **I4** | **EVERY F1–F7 CORRECTION IS **PROVED ON THE DOUBLES** — the instrument's own deterministic harness — before any real unit is run.** The manifest records: **"NONE OF THESE CHANGES HAS BEEN MADE"** | **NOT DONE** — **the F1–F7 acceptance criteria have NO recorded evidence, because no execution exists** |
| **I5** | **THE AUDIT's ALLOCATION IS FIXED IN THE PACKAGE BEFORE ANY UNIT RUNS**, and its outcome must be passed before the affected contrasts are read | **THE ALLOCATION IS NOW WRITTEN OUT AND SUMS TO 24; THE GATE IS IN THE PROTOCOL** |
| **I6** | **D4's PERMUTATION SEED IS PUBLISHED IN THE MANIFEST BEFORE EXECUTION** | **NOT DONE** |
| **I7** | **D6's FULL-LENGTH COMBINED-TREE EQUIVALENCE RE-PROOF** passes, with the path gate green and the mutation caught | **NOT DONE** — **and it is an E1 re-proof (§3, D9-c)** |
| **I8** | **THE REGISTER ENTRY (D7) IS APPLIED** | **NOT DONE** |

---

## 6. The findings already established — the reviewer's starting point, to be re-checked

**THE BUILDER's INDEPENDENT VERIFICATION OF THE SUBMITTED TAG IS RECORDED IN
`docs/SIR_NEXT1_INDEPENDENT_VERIFICATION_RECORD.md`. **IT IS A STARTING POINT
FOR THE REVIEWER, NOT A SUBSTITUTE FOR THE REVIEW, AND EVERY ITEM IN IT IS
THE REVIEWER's TO CONFIRM OR OVERTURN.****

**THE MATERIAL ITEM AMONG THEM, WHICH THE REVIEWER MUST ASSESS:**

**DEFECT 1 — THE VERIFIER's PASS IS A PROPERTY OF A PARTICULAR WORKING TREE,
AND THE PACKAGE DOES NOT SAY SO.** **THE 26 SiR-ICE BOUND FILES AND ONE
NEXT-1 BOUND INPUT ARE BOUND TO CHECKOUT-SPECIFIC BYTES; THE 240 HISTORICAL
UNITS ARE NOT IN GIT; AND A FRESH CHECKOUT OF THE TAG PRODUCES **28 VERIFIER
FAILURES** THAT ARE ARTEFACTS OF THE CHECKOUT, NOT DEFECTS. **A REVIEWER WHO
CHECKS OUT THE TAG — THE MOST NATURAL WAY TO REVIEW AN IMMUTABLE ARTEFACT —
WILL SEE A BROKEN PACKAGE UNLESS TOLD OTHERWISE. **THE VERIFICATION SHOULD BE
RE-EXPRESSED IN A CHECKOUT-INDEPENDENT FORM (BLOB DIGESTS FOR EVERY BINDING,
AND THE HISTORICAL INVENTORY VERIFIED FROM A TRACKED MANIFEST RATHER THAN FROM
THE UNTRACKED RESULT TREE).****

---

## 7. What the reviewer may and may not do

**MAY:** read every file; run the read-only verifier, handover check and the
three permitted integrity test files in the main working tree; run read-only
git and inspection commands; **check out the tag into a scratch worktree for
inspection**; and deliver findings and dispositions.

**MAY NOT:** modify, create or delete any file in the repository; **run any
experiment**; commit anything; **change the review target**; or treat any part
of this request, the builder's response matrices, or the two cold agent reviews
as an approval.

**THE VERDICT REQUIRED:** **APPROVE**, **APPROVE WITH CONDITIONS**, or **RETURN
FOR REVISION** — with, for every finding, the severity, the exact file and
line, the evidence observed, and what would change the package; **plus a
disposition for every decision in §4; plus a statement on each of D9-a to
D9-d; plus a separate list of the outstanding implementation requirements.**

**THE VERDICT AUTHORIZES NOTHING.** **NO NEXT-1 UNIT MAY RUN UNDER IT: THE
MANIFEST LIVES UNDER `authorization/ungranted/`, AND A SEPARATE GRANT NAMING
THE PACKAGE DIGEST, THE PROTOCOL DIGEST AND THE UNIT COUNT IS REQUIRED. **THE
REVIEW IS NOT THAT GRANT.**

---

## 8. One-line summary

**THE REVISED PACKAGE IS PRESERVED AT `next1-prereg-submitted-r2` /
`e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`; AND **THE EARLIER SUBMITTED PACKAGE REMAINS PRESERVED AT `next1-prereg-submitted` /
`350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33`; THE
EARLIER IDENTITY IS PRESERVED AT `next1-prereg-18d787ff`; THE REVIEWER MUST
VERIFY BOTH, MUST ASSESS D9's SCOPE ITEM BY ITEM, MUST NOT SELECT A TOLERANCE,
MUST DISPOSE OF EVERY DECISION EXPLICITLY, AND MUST NOTE THAT THE PACKAGE's
VERIFICATION IS NOT CHECKOUT-INDEPENDENT.**
