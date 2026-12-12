# NEXT-1 — Independent Verification Record of the **SECOND** submitted identity

> **THIS IS THE BUILDER's OWN VERIFICATION OF THE SUBMITTED TAG, PERFORMED WITH
> FRESH PROBES RATHER THAN THE PACKAGE's OWN TESTS, **AND IT IS **NOT** A
> REVIEW.** **IT IS NOT A SUBSTITUTE FOR THE INDEPENDENT HUMAN REVIEW, AND
> NOTHING IN IT APPROVES ANYTHING.**
> **THIS DOCUMENT IS **NOT** A BOUND INPUT OF ANY PACKAGE, SO IT DOES NOT MOVE A
> REVIEW TARGET.**

**THE TARGET MEASURED BY THIS RECORD:** tag `next1-prereg-submitted`, commit
`603bb09db186506cef8bafc4a3ee36824cccb1d4`, protocol digest
`350c40fe66b8f3666ef193724f4dd1fb2383584f5efa9b8412c68f6c8fa95b33`.

**AND THIS RECORD IS **NOT** THE RECORD OF THE PACKAGE NOW UNDER REVIEW.** **THE
SOURCE-LEVEL TECHNICAL REVIEW OF 2026-12-12 RETURNED THAT PACKAGE FOR REVISION
WITH THREE CRITICAL DEFECTS, **SO IT WAS REVISED AND GIVEN A **THIRD** IDENTITY
— TAG `next1-prereg-submitted-r2`, COMMIT `e0f7306f4f66fcfeb3a3df86b14dca0584472e6c`,
PROTOCOL DIGEST `e4d79d40199ace6309e9f76dd792494626912830ef3f231a28055a81d4227443`
— **AND THE VERIFICATION OF **THAT** PACKAGE, WITH EVERY RESULT LABELLED BY THE
REVIEW's OWN FOUR STATUSES, IS `docs/SIR_NEXT1_TECHNICAL_REVIEW_RESPONSE_2026-12-12.md`.
**THE PROBES BELOW WERE MEASURED **AGAINST THE SECOND IDENTITY**, AND THEY ARE
RETAINED AS THE RECORD OF **WHAT WAS VERIFIED THEN** — **THEY ARE NOT RESTATED
AS IF THEY MEASURED THE THIRD, BECAUSE THEY DID NOT.**

**THE METHOD: **THE TAG WAS MATERIALISED AS A **DETACHED WORKTREE** IN A
SCRATCH DIRECTORY, AND EVERY PROBE BELOW WAS WRITTEN FRESH AGAINST THAT
IMMUTABLE TREE — **NOT RUN FROM THE PACKAGE's OWN TEST SUITE.** **THE POINT
IS TO TEST WHETHER THE CORRECTIONS HOLD, NOT WHETHER THE PACKAGE's TESTS SAY
THEY HOLD.**

---

## 1. The corrections, independently verified — **20 of 21 probes hold**

| The probe | The result | The evidence observed |
|---|---|---|
| **F3-a: an unenumerated but LOADED module IS verified against its own blob** | **HOLDS** | `the verified digests: ['pkg/__init__.py', 'pkg/other.py', 'pkg/sub.py']` — **the verification now covers files the manifest never listed** |
| **F3-b: the in-place edit of an unenumerated loaded module IS CAUGHT** | **HOLDS** | `the loaded module pkg.sub does not match its blob at the pinned commit: a69d4e37f095ea00 != 3da6c4b355804b26` — **the second cold review's bypass is closed** |
| **F3-c: the in-place edit of an enumerated file IS CAUGHT** | **HOLDS** | `the pinned file pkg/__init__.py does not match the pinned commit's blob: b1e6a5e92a0650bb != e13df8c44af5dea1` |
| **F3-d: a module under a PINNED PACKAGE NAME loaded from OUTSIDE the root FAILS CLOSED** | **HOLDS** | `the module pkg was loaded from …, which is OUTSIDE the pinned root …: a live path has overridden the pinned implementation` |
| **D8-a: the purge removes the DOTTED submodules** | **HOLDS** | `the purged: ['pkg', 'pkg.other', 'pkg.sub']` |
| **D8-b1: the identity REFUSES a call with no pin argument** | **HOLDS** | `resolve_execution_identity() missing 2 required keyword-only arguments: 'the_pin' and 'the_pin_verification'` — **THE PIN IS MANDATORY **AT THE SIGNATURE LEVEL**, WHICH IS STRONGER THAN A RUNTIME CHECK** |
| **D8-b2: the identity REFUSES an explicit null pin** | **HOLDS** | `the execution identity is not established: the pinned substrate is not established …` |
| **D8-c: a dirty reused worktree is REFUSED** | **HOLDS** | `the pinned worktree … is at the pinned commit but is NOT CLEAN: M a.py` — **the refusal is for the RIGHT REASON, not merely a commit mismatch** |
| **F2-a: the cross-document consistency check ACTUALLY FIRES** | **HOLDS** | **A STALE COUNT WAS INJECTED INTO A COPY OF THE PROTOCOL AND THE VERIFIER FAILED WITH THE EXPECTED FINDING** — `the verifier exit: 1; the finding is present: True` — **so the check is not merely present, it is effective** |
| **SCHEMA-a: a real produced record VALIDATES against the bound schema** | **HOLDS** | `valid` |
| **SCHEMA-b: an undeclared property is REJECTED** | **HOLDS** | `rejected` — **the schema's `additionalProperties: false` bites** |
| **SCHEMA-c: the verifier PERFORMS the schema validation** | **HOLDS** | `the call is present in the verifier's main flow` — **not a key-presence check** |
| **MAN-a: the manifest's protocol digest equals the protocol's own sha256** | **HOLDS** | `350c40fe66b8f3666ef19372… == 350c40fe66b8f3666ef19372…` |
| **MAN-b1: every bound input's WORKING-TREE digest matches at the tag** | **DOES NOT HOLD** | **the mismatches: ['scripts/m1_repeatability.py: the working-tree digest differs'] — **SEE DEFECT 1** |
| **MAN-b2: every bound input's BLOB digest matches at the inputs commit** | **HOLDS** | `20 of 20 match` — **the checkout-independent form is intact** |
| **MAN-c: the manifest carries every decision D1–D9** | **HOLDS** | `D1-D9 all present` |
| **MAN-d: the manifest records D9's status** | **HOLDS** | `OPEN - THE SOURCE AND THE BASIS ARE ESTABLISHED (docs/SIR_NEXT1_D9_TOLERANCE_SOURCE_RECORD.md); THE NUMERIC VALUE IS NOT …` |
| **MAN-e: the manifest's matrix is the 13-cell-condition design** | **HOLDS** | `{"the_arm_units": 192, "the_audit_allocation": "one re-run per cell-condition (13), plus two extra for each of the four attribution-critical arms (8), plus two extra for the C3 intact cell (2), plus …"}` |
| **CHK-a: the SiR-ICE bound files are CHECKOUT-DEPENDENT** | **HOLDS** | `the main tree: 97dedfe5040f72b3… the fresh worktree: b15b3710d3ae8222… (the same blob)` |
| **CHK-b: the NEXT-1 PROTOCOL digest IS checkout-independent** | **HOLDS** | `the main tree: 350c40fe66b8f3666ef19372… the worktree: 350c40fe66b8f3666ef19372…` |
| **CHK-c: the 240 historical units live OUTSIDE git** | **HOLDS** | `240 on disk, 1 tracked in git` |

**AND THE PACKAGE's OWN SUITE AT THE TAG: **56 of 56 TESTS PASS.**

---

## 2. REMAINING DEFECTS

### Defect 1 — THE VERIFICATION IS NOT CHECKOUT-INDEPENDENT, AND THE PACKAGE DOES NOT DECLARE IT

**SEVERITY: MAJOR FOR THE REVIEW PROCESS; NOT A DEFECT IN THE SCIENTIFIC
DESIGN.**

**THE MEASUREMENT: **IN A FRESH WORKTREE OF THE SUBMITTED TAG, THE VERIFIER
REPORTS **28 FAILURES**: 26 "a bound file changed" (the SiR-ICE closed
package), 1 "a bound input changed since the manifest was built:
`scripts/m1_repeatability.py`", AND 1 "the SiR-ICE scope root holds 0 units, not
240".**

**THE CAUSES, EACH ESTABLISHED:**
1. **THE SiR-ICE BOUND FILES ARE BOUND TO A CHECKOUT-SPECIFIC BYTE FORM.**
   `git ls-files --eol` reports `i/lf w/crlf attr/text eol=lf` **in the main
   working tree**: the main tree's files carry CRLF while a fresh checkout
   materialises LF **from the same blob**. `src/integration/als_real.py` is
   `97dedfe5…` in the main tree and `b15b3710…` in a fresh worktree.
2. **THE SAME PHENOMENON FOR ONE NEXT-1 BOUND INPUT**, `scripts/m1_repeatability.py`
   — **which is ALSO THE FILE WHOSE HARD-CODED LIVE PATH MUST BE REPLACED
   (IMPLEMENTATION REQUIREMENT I3)** — **SO THE ONE FILE THAT MUST CHANGE IS
   ALSO THE ONE WHOSE BINDING IS CHECKOUT-DEPENDENT.**
3. **THE 240 HISTORICAL `cell_run.json` ARTEFACTS ARE NOT IN GIT** (240 on disk,
   1 tracked path), so no checkout can contain them.

**WHY IT MATTERS: **AN INDEPENDENT REVIEWER WHO CHECKS OUT THE TAG — **THE MOST
NATURAL WAY TO REVIEW AN IMMUTABLE ARTEFACT — **WILL SEE 28 FAILURES AND WILL
REASONABLY CONCLUDE THE PACKAGE IS BROKEN. **THE PACKAGE's OWN CLAIM THAT "THE
VERIFIER PASSES" IS TRUE ONLY OF A PARTICULAR WORKING TREE, AND THE PACKAGE
DOES NOT SAY SO.**

**THE FIX (AN IMPLEMENTATION REQUIREMENT, NOT A DECISION): **RE-EXPRESS THE
VERIFICATION IN A CHECKOUT-INDEPENDENT FORM — **BLOB DIGESTS FOR EVERY
BINDING** (THE MECHANISM ALREADY EXISTS FOR THE 20 PACKAGE INPUTS AND FOR THE
EXTERNAL SUBSTRATES; **IT IS SIMPLY NOT USED FOR THE 26 SiR-ICE BOUND FILES**)
— **AND VERIFY THE HISTORICAL INVENTORY FROM A TRACKED MANIFEST RATHER THAN
FROM THE UNTRACKED RESULT TREE.**

### Defect 2 — THE PROBE's SELF-ATTESTATION IS VACUOUS AGAINST A LYING IMPLEMENTATION

**SEVERITY: OBSERVATION, ALREADY DOCUMENTED IN THE PROTOCOL.**

**THE IDENTITY MODULE REQUIRES `the_probe_source_digest == the_implementation_digest`,
WHICH PROVES ONLY THAT THE PROBE IS INTERNALLY CONSISTENT. **A LYING
IMPLEMENTATION COULD REPORT BOTH.** **THE INDEPENDENT ANCHOR IS THE PIN**,
WHICH VERIFIES THE LOADED FILE AGAINST **THE REPOSITORY** RATHER THAN AGAINST
THE PROBE's WORD — **AND THAT IS NOW ENFORCED (F3-a to F3-d).** **NO CHANGE IS
PROPOSED; THE POINT IS RECORDED SO THE REVIEWER CAN JUDGE WHETHER THE PACKAGE's
SCOPING IS ADEQUATE.**

### Defect 3 — THE PIN's DEFAULT IS STILL THE LIVE TREE

**SEVERITY: OBSERVATION, ALREADY DOCUMENTED; **THIS IS IMPLEMENTATION
REQUIREMENT I1/I3**, NOT A HIDDEN DEFECT.****

**`scripts/m1_repeatability.py` STILL READS
`os.environ.get("SIR_NEXT1_PINNED_ICARUS_ROOT", r"C:/Users/user/fly-cognition")`,
SO AN EXECUTION THAT DOES NOT SET THE VARIABLE RUNS AGAINST THE MOVING LIVE
TREE.** **THE PROTOCOL LISTS THE WIRING AS A PRE-EXECUTION DELIVERABLE AND D8
AS OPEN FOR EXACTLY THIS REASON — **BUT THE DEFAULT SHOULD BE MADE FAIL-CLOSED
BEFORE ANY EXECUTION, SO THAT THE FAILURE MODE IS AN ERROR RATHER THAN A SILENT
LIVE-TREE RUN.**

---

## 3. UNRESOLVED DECISIONS

**NONE OF THESE IS CLOSED BY THE VERIFICATION ABOVE. **THE FULL DISPOSITION
TABLE IS IN `docs/SIR_NEXT1_INDEPENDENT_REVIEW_REQUEST.md` §4.**

| The decision | The state | Who must dispose of it |
|---|---|---|
| **D1** | **SETTLED at 336 units**, with the audit-gate condition binding | — |
| **D2** | **OPEN — the control-compliance tolerance: the magnitude criterion's +0.10 is inherited, the CI upper bound of +0.25 is new and needs sign-off** | **THE REVIEWER** |
| **D3** | **OPEN — whether the identity-dissociation mapping is regenerated per seed or fixed across the run** | **THE REVIEWER / IMPLEMENTATION** |
| **D4** | **OPEN — the published permutation seed for the block order** | **TO BE FIXED AT PACKAGE BUILD** |
| **D5** | **OPEN — the exact derivation of the outcome-blind drive** (criterion fixed) | **THE REVIEWER / IMPLEMENTATION** |
| **D6** | **OPEN — the cost and scheduling of the full-length combined-tree equivalence re-proof** | **THE OWNER** |
| **D7** | **OPEN — whether the NEXT-1 register entry is applied now or folded into the rebuild** | **THE OWNER** |
| **D8** | **OPEN — the mechanism is implemented and independently verified above; **THE EXECUTION-PATH WIRING IS NOT** | **THE OWNER, ON THE REVIEWER's ASSESSMENT** |
| **D9** | **OPEN — the source and the measurement basis are established; **THE NUMERIC VALUE IS NOT, AND HAS NOT BEEN SELECTED** | **THE OWNER OR THE REVIEWER, ON THE ESTABLISHED BASIS** |

---

## 4. OUTSTANDING IMPLEMENTATION REQUIREMENTS

**THESE ARE DELIVERABLES, NOT DECISIONS. **NONE IS CLOSED BY THE VERIFICATION
ABOVE, AND NONE MAY BE TREATED AS CLOSED BY THE REVIEW.**

| # | The requirement | The state |
|---|---|---|
| **I1** | **THE EXECUTION PATH IS WIRED TO THE PIN** — the harness calls the pinned loaders with the pinned root and the guard's verification, so the pin is **enforced in the execution**, not only available in the library | **NOT DONE** |
| **I2** | **EACH UNIT's IDENTITY RECORD AND RECEIPT DIGESTS ARE APPENDED TO THE HASH-CHAINED RUN LEDGER **AT CREATION****, before the artefact is finalised | **NOT DONE** |
| **I3** | **THE HARD-CODED LIVE-PATH INJECTION IN `scripts/m1_repeatability.py` IS REPLACED** | **NOT DONE** — **and this is the same file whose binding is checkout-dependent (defect 1)** |
| **I4** | **EVERY F1–F7 CORRECTION IS **PROVED ON THE DOUBLES** before any real unit is run.** The manifest records: **"NONE OF THESE CHANGES HAS BEEN MADE"** | **NOT DONE** — **the F1–F7 criteria have no recorded evidence, because no execution exists** |
| **I5** | **THE AUDIT's ALLOCATION IS FIXED IN THE PACKAGE BEFORE ANY UNIT RUNS** | **THE ALLOCATION IS WRITTEN OUT AND SUMS TO 24; THE GATE IS IN THE PROTOCOL** |
| **I6** | **D4's PERMUTATION SEED IS PUBLISHED IN THE MANIFEST BEFORE EXECUTION** | **NOT DONE** |
| **I7** | **D6's FULL-LENGTH COMBINED-TREE EQUIVALENCE RE-PROOF** passes, with the path gate green and the mutation caught | **NOT DONE** — **and it is an E1 re-proof** |
| **I8** | **THE REGISTER ENTRY (D7) IS APPLIED** | **NOT DONE** |
| **I9** | **THE VERIFICATION IS RE-EXPRESSED IN A CHECKOUT-INDEPENDENT FORM** (defect 1) | **NOT DONE** |

---

## 5. What this record does not establish

- **IT IS NOT A REVIEW.** **IT IS THE BUILDER CHECKING ITS OWN WORK AGAINST
  FRESH PROBES, WHICH IS THE WEAKEST FORM OF CHECKING AND IS EXACTLY WHAT THE
  TWO COLD REVIEWS SHOWED IS INSUFFICIENT.**
- **IT DOES NOT VERIFY THE SCIENTIFIC QUESTION**, the effect-size assumptions,
  the attribution design or the analysis — **the reviewer's work.**
- **IT DOES NOT ESTABLISH THAT THE F1–F7 INSTRUMENT CORRECTIONS BEHAVE AS
  SPECIFIED**, **BECAUSE THEY HAVE NOT BEEN MADE** (I4).
- **IT DOES NOT ESTABLISH THAT THE EXECUTION WOULD BE PINNED**, **BECAUSE THE
  EXECUTION PATH IS NOT WIRED** (I1, I3).
- **IT DOES NOT SELECT AN E2 TOLERANCE, AND IT DOES NOT RECOMMEND ONE.**
- **IT AUTHORIZES NOTHING. **ZERO NEXT-1 UNITS HAVE BEEN RUN, NO GRANT EXISTS,
  AND THE MANIFEST LIVES UNDER `authorization/ungranted/`.**
